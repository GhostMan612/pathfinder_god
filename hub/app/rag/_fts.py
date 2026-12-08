# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================

"""Shared FTS5 MATCH query construction.

Two call sites built their own escaping and diverged: `retriever.py` OR-joined
the tokens, `raw_fallback.py` did not. Because FTS5 treats a bare multi-word
string as an implicit AND, every ordinary multi-word question through the
tier-2 fallback returned zero hits.

Quoting every token also removes an entire class of syntax errors: FTS5 rejects
a bare `and`/`or`/`not` in leading or trailing position, so a query like
"how do I attack and" was a hard error rather than a query.
"""

import re

# Characters FTS5 reads as operators. Stripped outright rather than padded with
# spaces, which left dangling operators behind.
_FTS_OPERATORS = "*-+():|@{}[]^~,;\\/"
_KEYWORDS = {"and", "or", "not", "near"}

# Words that carry no retrieval signal but appear in most tabletop questions.
# Left in, they dominate the posting-list union: "attack" and "damage" match
# thousands of the 44k rows each, so every extra disjunct makes FTS5 union
# larger before it can rank anything.
_STOPWORDS = frozenset(
    {
        "the", "and", "how", "what", "are", "rules", "for", "does", "can",
        "you", "tell", "me", "about", "roll", "check", "with", "this", "that",
        # plus the rest of the ordinary connective tissue of a question
        "a", "an", "as", "at", "be", "been", "but", "by", "did", "do", "had",
        "has", "have", "i", "if", "in", "into", "is", "it", "its", "of", "on",
        "or", "our", "shall", "so", "than", "their", "them", "then", "there",
        "these", "they", "was", "we", "were", "when", "where", "which",
        "who", "why", "will", "would", "your",
    }
)

# Upper bound on disjuncts in the OR-chain. Past this the tail terms add cost
# far faster than they add recall.
_MAX_TOKENS = 8


def build_match_query(query: str) -> str:
    """Build a safe FTS5 MATCH expression from free-form user text.

    Returns an empty string when nothing searchable remains, so callers can
    short-circuit instead of issuing a MATCH that matches nothing.

    At most _MAX_TOKENS (8) disjuncts are emitted, longest-token-first, so cost
    stops scaling with question length. Sorting by length is deliberate: the
    longest words are the distinctive rule names and mechanics ("grapple",
    "flanking"), while the short ones are the high-frequency noise that the
    cap would otherwise keep and the signal would be dropped.
    """
    cleaned = query or ""
    for ch in _FTS_OPERATORS:
        cleaned = cleaned.replace(ch, " ")
    cleaned = cleaned.replace("?", " ")
    cleaned = " ".join(cleaned.split())

    tokens = [
        t
        for t in cleaned.lower().split()
        if len(t) > 2 and t not in _KEYWORDS and t not in _STOPWORDS
    ]
    if not tokens:
        # Everything was a stopword or too short. The fallback deliberately
        # does NOT re-admit stopwords: a query made entirely of them ("what is
        # this about tell me rules") would otherwise rebuild the exact
        # high-frequency posting-list union the cap exists to avoid. Returning
        # "" lets the caller short-circuit, which is cheaper and more honest
        # than searching for "the"-shaped noise.
        return ""

    # Longest first, then cap.
    tokens.sort(key=len, reverse=True)
    tokens = tokens[:_MAX_TOKENS]

    # Quote each token so it can never be parsed as FTS5 syntax. Doubling an
    # embedded double quote is the FTS5 escape for a literal quote.
    return " OR ".join('"' + t.replace('"', '""') + '"' for t in tokens)


def normalize_edition(edition: str | None) -> str:
    """Map any user-supplied edition spelling onto '2e' | '1e' | 'both'.

    Previously only the exact strings 'both', '2e', '1e', '2E', '1E' worked.
    Anything else ('Both', 'BOTH', 'pf2', '', 'both ') fell through to a
    `WHERE system = <uppercased input>` bind and silently matched nothing.

    Single implementation: ``app.rag.search`` imports this one. Unknown
    spellings fall back to 'both' (search both editions) rather than
    passing the raw string through to a query that can match nothing.
    """
    value = (edition or "").strip().lower()
    if value in ("", "both", "all", "any", "default"):
        return "both"
    if value in ("1e", "1", "pf1", "pf1e", "pathfinder1", "pathfinder 1e", "pathfinder first edition", "first"):
        return "1e"
    if value in ("2e", "2", "pf2", "pf2e", "pathfinder2", "pathfinder 2e", "pathfinder second edition", "remaster", "second"):
        return "2e"
    return "both"


def editions_for(edition: str | None) -> list[str]:
    """Ordered list of uppercase DB system codes to search.

    Strict-by-default: '1e' searches only 1E; '2e' searches only 2E.
    'both' searches 2E then 1E so second-edition rules win ties.
    """
    norm = normalize_edition(edition)
    if norm == "1e":
        return ["1E"]
    if norm == "2e":
        return ["2E"]
    return ["2E", "1E"]


_WORD_RE = re.compile(r"\s+")


def tokenize(query: str) -> list[str]:
    """Split already-escaped text into tokens."""
    return [t for t in _WORD_RE.split(query or "") if t]