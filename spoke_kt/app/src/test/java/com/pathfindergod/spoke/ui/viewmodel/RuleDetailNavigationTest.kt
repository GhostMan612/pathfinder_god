// As Above, So Below. As Within, So Without.
// The Future Dictates the Past and the Past is Always Present.

package com.pathfindergod.spoke.ui.viewmodel

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class RuleDetailNavigationTest {
    @Test
    fun openingDetailFromResultsStartsEmptyStack() {
        assertEquals(emptyList<String>(), RuleDetailNavigation.push(emptyList(), null))
        assertEquals(listOf("monster"), RuleDetailNavigation.push(emptyList(), "monster"))
    }

    @Test
    fun oneHopJumpPushAndBackPopRestorePreviousEntity() {
        val afterFirstOpen = RuleDetailNavigation.push(emptyList(), null)
        val afterMonster = RuleDetailNavigation.push(afterFirstOpen, "monster")
        val afterJump = RuleDetailNavigation.push(afterMonster, "spell")
        assertEquals(listOf("monster", "spell"), afterJump)

        val (target, remaining) = RuleDetailNavigation.pop(afterJump)
        assertEquals("spell", target)
        assertEquals(listOf("monster"), remaining)

        val (previous, root) = RuleDetailNavigation.pop(remaining)
        assertEquals("monster", previous)
        assertEquals(emptyList<String>(), root)
    }

    @Test
    fun poppingEmptyStackClosesDetail() {
        val (target, remaining) = RuleDetailNavigation.pop(emptyList())
        assertNull(target)
        assertEquals(emptyList<String>(), remaining)
    }
}
