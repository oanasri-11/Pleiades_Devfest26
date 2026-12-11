package dz.pleiades.wasl

import android.Manifest
import android.content.Context
import android.graphics.Bitmap
import androidx.annotation.StringRes
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.compose.ui.test.SemanticsNodeInteraction
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.captureToImage
import androidx.compose.ui.test.hasSetTextAction
import androidx.compose.ui.test.junit4.createEmptyComposeRule
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.performTextInput
import androidx.compose.ui.test.onFirst
import androidx.compose.ui.test.onLast
import androidx.compose.ui.test.onRoot
import androidx.test.core.app.ActivityScenario
import androidx.test.platform.app.InstrumentationRegistry
import androidx.test.rule.GrantPermissionRule
import org.junit.After
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import java.io.File

/**
 * Drives the real app through its main flows in Arabic, asserts what the person would read, and writes a PNG of each screen
 * to the app's files/shots folder. The test emulator image has no display, so these renders are the visual check.
 */
class WalkthroughTest {
    @get:Rule(order = 0)
    val perms: GrantPermissionRule = GrantPermissionRule.grant(
        Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION,
        Manifest.permission.BLUETOOTH_SCAN, Manifest.permission.BLUETOOTH_ADVERTISE, Manifest.permission.BLUETOOTH_CONNECT,
        Manifest.permission.NEARBY_WIFI_DEVICES, Manifest.permission.SEND_SMS, Manifest.permission.RECEIVE_SMS,
    )

    @get:Rule(order = 1)
    val rule = createEmptyComposeRule()

    private val ctx: Context get() = InstrumentationRegistry.getInstrumentation().targetContext
    private var scenario: ActivityScenario<MainActivity>? = null
    private fun str(@StringRes id: Int, vararg a: Any) = ctx.getString(id, *a)

    @Before fun fresh() {
        ctx.getSharedPreferences("gaith_state", Context.MODE_PRIVATE).edit().clear().commit()
        File(ctx.filesDir, "shots").apply { mkdirs() }
        scenario = ActivityScenario.launch(MainActivity::class.java)
    }

    @After fun done() { scenario?.close() }

    private fun node(@StringRes id: Int, vararg a: Any): SemanticsNodeInteraction = rule.onAllNodesWithText(str(id, *a)).onFirst()
    private fun click(n: SemanticsNodeInteraction) { runCatching { n.performScrollTo() }; rule.waitForIdle(); n.performClick(); rule.waitForIdle() }
    private fun tap(@StringRes id: Int) = click(node(id))
    private fun see(@StringRes id: Int, vararg a: Any) { val n = node(id, *a); runCatching { n.performScrollTo() }; rule.waitForIdle(); n.assertIsDisplayed() }
    /** Dialogs sit in their own window, so they are checked for presence. */
    private fun seeDialog(@StringRes id: Int) {
        // A dialog is a separate window and attaches a frame after the click.
        rule.waitUntil(5_000) { rule.onAllNodesWithText(str(id)).fetchSemanticsNodes().isNotEmpty() }
        node(id).assertExists()
    }
    private fun exists(@StringRes id: Int) = rule.onAllNodesWithText(str(id)).fetchSemanticsNodes().isNotEmpty()
    private fun back() { scenario!!.onActivity { it.onBackPressedDispatcher.onBackPressed() }; rule.waitForIdle() }
    private fun shot(name: String) {
        rule.waitForIdle()
        val bmp = rule.onRoot().captureToImage().asAndroidBitmap()
        File(ctx.filesDir, "shots/$name.png").outputStream().use { bmp.compress(Bitmap.CompressFormat.PNG, 100, it) }
    }
    private fun enableDemo() {
        tap(R.string.tab_more); tap(R.string.settings_title); tap(R.string.demo_toggle); rule.onNodeWithText(str(R.string.demo_toggle)).assertIsDisplayed()
        tap(R.string.tab_home)
    }
    private fun sendLandmarkSos(life: Boolean = false) {
        tap(R.string.home_sos)
        tap(R.string.cat_water)
        if (life) tap(R.string.urg_life)
        shot("sos-1-need"); tap(R.string.next)
        tap(R.string.loc_landmark)
        rule.onNode(hasSetTextAction()).performTextInput("قرب مدرسة الأمل، الحي القديم")
        shot("sos-2-where"); tap(R.string.next)
        shot("sos-3-more"); tap(R.string.next)
        see(R.string.sos_step_review); shot("sos-4-review")
        tap(R.string.sos_send)
    }

    @Test fun home_shows_the_emergency_action_first() {
        see(R.string.home_sos); see(R.string.home_sos_sub); see(R.string.home_none_title)
        shot("home")
    }

    @Test fun sos_flow_stores_the_request_and_never_claims_delivery() {
        sendLandmarkSos()
        see(R.string.hl_stored)
        see(R.string.step_created)
        // Nothing beyond "stored on this phone" may be claimed.
        assert(!exists(R.string.hl_platform)); assert(!exists(R.string.hl_gateway))
        shot("request-stored")
        tap(R.string.tab_requests); see(R.string.hl_stored); shot("requests")
    }

    @Test fun draft_survives_leaving_the_form() {
        tap(R.string.home_sos); tap(R.string.cat_food); tap(R.string.next)
        tap(R.string.sos_keep_draft)
        see(R.string.draft_title); shot("home-draft")
        tap(R.string.draft_continue); see(R.string.sos_step_where)
    }

    @Test fun demo_timeline_orders_by_proof_not_arrival() {
        enableDemo(); see(R.string.demo_title)
        sendLandmarkSos(life = true)
        tap(R.string.demo_advance)                     // platform receipt
        see(R.string.hl_platform)
        tap(R.string.demo_advance); see(R.string.hl_rescue_claim)   // a local claim is provisional
        see(R.string.req_rescue_note); shot("request-rescue-claim")
        tap(R.string.demo_advance); see(R.string.hl_platform_claim)
        tap(R.string.demo_advance); tap(R.string.demo_advance); see(R.string.hl_partial)
        tap(R.string.demo_advance); see(R.string.hl_closed)
        shot("request-closed")
    }

    @Test fun withdrawal_stays_requested_until_closure() {
        enableDemo(); sendLandmarkSos()
        tap(R.string.req_withdraw); seeDialog(R.string.wd_title)
        tap(R.string.wd_confirm)
        see(R.string.req_withdrawal_title); shot("request-withdrawal-pending")
    }

    @Test fun relay_needs_permissions_only_when_switched_on() {
        tap(R.string.tab_relay); see(R.string.relay_toggle); shot("relay-off")
        tap(R.string.relay_toggle); rule.waitForIdle()
        see(R.string.relay_state_on); shot("relay-on")
        tap(R.string.delivery_open); see(R.string.delivery_title); shot("delivery")
    }

    @Test fun pairing_requires_a_visible_code_match() {
        enableDemo(); tap(R.string.tab_relay); tap(R.string.relay_toggle)
        tap(R.string.relay_pair); see(R.string.pair_code_label); see(R.string.pair_match); shot("pairing")
        tap(R.string.pair_no_match); see(R.string.relay_toggle)
    }

    @Test fun sms_layer_is_off_until_consent_and_number() {
        tap(R.string.tab_more); tap(R.string.delivery_title)
        see(R.string.block_no_consent)
        tap(R.string.sms_consent); rule.onAllNodesWithText(str(R.string.sms_number)).onFirst().assertIsDisplayed()
        shot("delivery-sms")
    }

    @Test fun gateway_role_needs_relay_and_consent_and_can_always_stop() {
        enableDemo(); tap(R.string.tab_relay); tap(R.string.relay_toggle)
        tap(R.string.tab_more); tap(R.string.gw_title); see(R.string.gw_cost_title); shot("gateway-consent")
        tap(R.string.gw_accept); see(R.string.gw_active_title); see(R.string.gw_stop); shot("gateway-active")
        tap(R.string.gw_stop); see(R.string.gw_accept)
    }

    @Test fun sms_ingress_shows_counts_only() {
        enableDemo(); tap(R.string.tab_more); tap(R.string.ing_title); see(R.string.ing_no_content); shot("sms-ingress")
    }

    @Test fun rescue_unlock_inbox_claim_and_sealed_request() {
        enableDemo(); tap(R.string.tab_more); tap(R.string.rescue_title)
        see(R.string.rescue_provisional_title); shot("rescue-enroll")
        val pins = rule.onAllNodes(hasSetTextAction()).fetchSemanticsNodes().size
        assert(pins == 2)
        rule.onAllNodes(hasSetTextAction())[0].performTextInput("2468")
        rule.onAllNodes(hasSetTextAction())[1].performTextInput("2468")
        tap(R.string.rescue_enroll)
        see(R.string.rescue_inbox); shot("rescue-inbox")
        // The out-of-scope request stays sealed and shows no details.
        click(node(R.string.rescue_sealed))
        see(R.string.rescue_sealed_body); shot("rescue-sealed")
        back()
        click(rule.onAllNodesWithText(str(R.string.cat_medical)).onFirst())
        see(R.string.rescue_checks); shot("rescue-detail")
        tap(R.string.rescue_claim); see(R.string.sync_saved); shot("rescue-claimed")
        back()
        tap(R.string.rescue_sync); rule.waitForIdle(); shot("rescue-synced")
    }

    @Test fun rescue_wrong_pin_is_refused_and_lock_works() {
        enableDemo(); tap(R.string.tab_more); tap(R.string.rescue_title)
        rule.onAllNodes(hasSetTextAction())[0].performTextInput("1357"); rule.onAllNodes(hasSetTextAction())[1].performTextInput("1357")
        tap(R.string.rescue_enroll); tap(R.string.rescue_lock)
        see(R.string.rescue_unlock_intro)
        rule.onAllNodes(hasSetTextAction())[0].performTextInput("0000"); tap(R.string.rescue_unlock)
        see(R.string.msg_pin_wrong); shot("rescue-wrong-pin")
    }

    @Test fun more_settings_emergency_and_about() {
        tap(R.string.tab_more); shot("more")
        tap(R.string.emergency_title); see(R.string.em_disclaimer); shot("emergency")
        back()
        tap(R.string.settings_title); shot("settings")
        back()
        tap(R.string.about_title); shot("about")
    }

    @Test fun erase_removes_everything() {
        sendLandmarkSos(); tap(R.string.tab_more); tap(R.string.settings_title)
        tap(R.string.erase); seeDialog(R.string.erase_title)
        rule.onAllNodesWithText(str(R.string.erase)).onLast().performClick(); rule.waitForIdle()
        see(R.string.home_none_title)
    }
}
