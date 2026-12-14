// ============================================================
// As Above, So Below. As Within, So Without.
// The Future Dictates the Past and the Past is Always Present.
// ============================================================

package com.pathfindergod.spoke.ui.designsystem

object GodTags {
    const val TOP_BAR_TITLE = "pg:nav:topbar:title"
    const val TOP_BAR_BACK = "pg:nav:topbar:back"
    const val TOP_BAR_MORE = "pg:nav:topbar:more"

    fun navTab(route: String): String = "pg:nav:tab:$route"

    const val MORE_SHEET = "pg:more:sheet"

    fun moreDestination(route: String): String = "pg:more:destination:$route"

    const val HOME_PARTY = "pg:home:party"
    fun homeQuickDie(sides: Int): String = "pg:home:quickroll:d$sides"
    fun homeDestination(route: String): String = "pg:home:destination:$route"
    const val HOME_ENCOUNTER = "pg:home:encounter"

    const val DICE_PIT = "pg:dice:pit"
    const val PIT_IGNITE_AGAIN = "pg:pit:ignite:again"
    const val DICE_RESULT = "pg:dice:result"
    const val DICE_FACE = "pg:dice:face"
    const val DICE_ROLL_BUTTON = "pg:dice:roll"
    const val DICE_HISTORY_CLEAR = "pg:dice:history:clear"

    fun diceDie(sides: Int): String = "pg:dice:die:d$sides"
    fun diceCount(count: Int): String = "pg:dice:count:$count"
    fun diceModifier(modifier: Int): String = "pg:dice:modifier:$modifier"
    fun diceKeep(keep: Int?): String = "pg:dice:keep:${keep ?: 0}"
    fun diceAdvantage(name: String): String = "pg:dice:advantage:$name"
    fun diceTarget(target: Int?): String = "pg:dice:target:${target ?: 0}"

    const val DICE_EXPLODE = "pg:dice:explode"

    const val COMBAT_ROUND = "pg:combat:round"
    const val COMBAT_ACTIVE = "pg:combat:active"
    const val COMBAT_SUMMON = "pg:combat:summon"
    const val COMBAT_ADD = "pg:combat:add"
    const val COMBAT_END_TURN = "pg:combat:endturn"
    const val COMBAT_DIALOG_CLOSE = "pg:combat:dialog:close"

    fun combatant(id: String): String = "pg:combat:combatant:$id"
    fun combatantDamage(id: String): String = "pg:combat:combatant:$id:damage"
    fun combatantHeal(id: String): String = "pg:combat:combatant:$id:heal"
    fun combatantConditions(id: String): String = "pg:combat:combatant:$id:conditions"
    fun combatantCondition(id: String, name: String): String =
        "pg:combat:combatant:$id:condition:$name"

    fun hero(id: Long): String = "pg:hero:card:$id"
    fun heroDelete(id: Long): String = "pg:hero:card:$id:delete"
    const val heroBack = "pg:hero:back"
    fun heroShare(id: Long): String = "pg:hero:detail:$id:share"
    fun heroSync(id: Long): String = "pg:hero:detail:$id:sync"
    fun heroCampaignRefresh(id: Long): String = "pg:hero:detail:$id:campaigns:refresh"
    fun heroCampaignChip(id: Long, campaignId: Int): String = "pg:hero:detail:$id:campaign:$campaignId"
    fun heroCampaignInput(id: Long): String = "pg:hero:detail:$id:campaign:input"
    fun heroCampaignApply(id: Long): String = "pg:hero:detail:$id:campaign:apply"
    fun heroCrossHubDialog(id: Long): String = "pg:hero:detail:$id:crosshub:dialog"
    fun heroCrossHubConfirm(id: Long): String = "pg:hero:detail:$id:crosshub:confirm"
    fun heroCrossHubCancel(id: Long): String = "pg:hero:detail:$id:crosshub:cancel"
    fun heroConflictDialog(id: Long): String = "pg:hero:detail:$id:conflict:dialog"
    fun heroConflictKeepMine(id: Long): String = "pg:hero:detail:$id:conflict:keep-mine"
    fun heroConflictUseServer(id: Long): String = "pg:hero:detail:$id:conflict:use-server"
    fun heroOutboxPending(id: Long): String = "pg:hero:detail:$id:outbox:pending"
    fun heroVerifyHandset(id: Long): String = "pg:hero:detail:$id:verify-handset"
    const val HERO_FORGE_FAB = "pg:hero:forge:fab"
    const val HERO_FORGE_PROMPT = "pg:hero:forge:prompt"
    const val HERO_FORGE_SUBMIT = "pg:hero:forge:submit"
    const val HERO_FORGE_CANCEL = "pg:hero:forge:cancel"
    const val HERO_EQUIPMENT = "pg:hero:detail:equipment"

    fun rule(rowId: Long): String = "pg:rules:card:$rowId"
    const val RULES_QUERY = "pg:rules:query"

    // Edition chips used GodTags.navTab("rules:all"/"rules:1e"/"rules:2e"),
    // borrowing the bottom-bar namespace for filter chips. Two nodes sharing a
    // tag in one tree break onNodeWithTag lookups.
    fun rulesEdition(edition: String): String = "pg:rules:edition:$edition"

    // The map viewer reused heroBack for its own back link, so a test that
    // navigated to a map and asserted the back button could match the hero
    // detail node instead.
    const val MAP_BACK = "pg:map:back"
    const val RULES_CLEAR = "pg:rules:clear"
    const val RULES_RESULT_COUNT = "pg:rules:result:count"

    fun map(mapId: String): String = "pg:map:card:$mapId"
    fun mapBanish(mapId: String): String = "pg:map:card:$mapId:banish"
    const val MAP_FAB = "pg:map:fab"
    const val MAP_CANVAS = "pg:map:viewer:canvas"
    const val MAP_SHARE = "pg:map:viewer:share"
    const val MAP_LAYER_GM = "pg:map:viewer:layer:gm"
    const val MAP_LAYER_PLAYER = "pg:map:viewer:layer:player"
    const val MAP_MODE_FLAT = "pg:map:viewer:mode:flat"
    const val MAP_MODE_CUBED = "pg:map:viewer:mode:cubed"
    const val MAP_DIORAMA = "pg:map:viewer:diorama"
    const val MAP_DIORAMA_RESET = "pg:map:viewer:diorama:reset"

    fun encounter(id: String): String = "pg:encounter:vault:$id"
    fun encounterDelete(id: String): String = "pg:encounter:vault:$id:delete"
    fun encounterDifficulty(difficulty: String): String =
        "pg:encounter:difficulty:$difficulty"

    const val ENCOUNTER_STATUS = "pg:encounter:status"

    const val CAMPAIGN_FAB = "pg:campaign:fab"
    const val CAMPAIGN_SUMMARIZE = "pg:campaign:summarize"

    const val LOOT_STATUS = "pg:loot:status"
    const val GOD_MODE_CHAT = "pg:god:mode:chat"
    const val GOD_MODE_LOOT = "pg:god:mode:loot"
    const val GM_STATE_CARD = "pg:gm:state"
    const val GM_TRANSCRIPT = "pg:gm:transcript"
    const val GM_CHOICES = "pg:gm:choices"
    const val GM_INPUT = "pg:gm:input"
    const val GM_SEND_TURN = "pg:gm:send:turn"
    const val GM_SEND_ASK = "pg:gm:send:ask"
    const val GM_STATUS = "pg:gm:status"
    const val GM_PROCESSOR_DIALOG = "pg:gm:processor:dialog"
    const val GM_PROCESSOR_SUBMIT = "pg:gm:processor:submit"
    const val GM_PROCESSOR_CANCEL = "pg:gm:processor:cancel"

    fun gmChoice(index: Int): String = "pg:gm:choice:$index"
    fun gmProcessorOption(index: Int): String = "pg:gm:processor:option:$index"

    fun settingsToggle(key: String): String = "pg:settings:toggle:$key"
    fun settingsTrack(key: String): String = "pg:settings:track:$key"
    const val SETTINGS_CONNECT = "pg:settings:connect"
    const val SETTINGS_API_KEY = "pg:settings:api_key"
    const val SETTINGS_CERT_PIN = "pg:settings:cert_pin"
    const val SETTINGS_REPLACE_KEY = "pg:settings:replace_key"
    const val SETTINGS_CLEAR_KEY = "pg:settings:clear_key"
    const val SETTINGS_VAULT_RESET = "pg:settings:vault_reset"
    const val SETTINGS_HUB_STATUS = "pg:settings:hub:status"
    const val SETTINGS_CREDITS = "pg:settings:credits"
    const val CREDITS_BACK = "pg:credits:back"
}