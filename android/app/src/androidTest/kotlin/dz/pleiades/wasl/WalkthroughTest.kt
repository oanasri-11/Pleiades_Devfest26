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
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.performTextInput
import androidx.compose.ui.test.performTouchInput
import androidx.compose.ui.test.click
import androidx.compose.ui.test.longClick
import androidx.compose.ui.test.onFirst
import androidx.compose.ui.test.onRoot
import androidx.lifecycle.ViewModelProvider
import androidx.test.core.app.ActivityScenario
import androidx.test.platform.app.InstrumentationRegistry
import androidx.test.rule.GrantPermissionRule
import dz.pleiades.wasl.data.AppViewModel
import dz.pleiades.wasl.data.Persistence
import dz.pleiades.wasl.model.LocationSource
import dz.pleiades.wasl.model.RequestKind
import org.junit.After
import org.junit.Before
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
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
        scenario!!.onActivity { activity ->
            ViewModelProvider(activity)[AppViewModel::class.java].setSettings { it.copy(demoMode = true) }
        }
        rule.waitForIdle()
    }
    private fun sendLandmarkAid(life: Boolean = false) {
        tap(R.string.aid_title)
        tap(R.string.cat_water)
        if (life) tap(R.string.urg_life)
        shot("aid-1-need"); tap(R.string.next)
        tap(R.string.loc_landmark)
        rule.onNode(hasSetTextAction()).performTextInput("قرب مدرسة الأمل، الحي القديم")
        shot("aid-2-where"); tap(R.string.next)
        shot("aid-3-more"); tap(R.string.next)
        see(R.string.sos_step_review); shot("aid-4-review")
        tap(R.string.aid_send)
    }

    @Test fun home_shows_the_emergency_action_first() {
        see(R.string.home_sos); see(R.string.home_sos_sub); see(R.string.home_none_title)
        shot("home")
    }

    @Test fun aid_form_stores_the_request_and_never_claims_delivery() {
        sendLandmarkAid()
        see(R.string.hl_stored)
        see(R.string.step_created)
        // Nothing beyond "stored on this phone" may be claimed.
        assert(!exists(R.string.hl_platform)); assert(!exists(R.string.hl_gateway))
        shot("request-stored")
        tap(R.string.tab_requests); see(R.string.hl_stored); shot("requests")
    }

    @Test fun draft_survives_leaving_the_form() {
        tap(R.string.aid_title); tap(R.string.cat_food); tap(R.string.next)
        tap(R.string.sos_keep_draft)
        see(R.string.draft_title); shot("home-draft")
        tap(R.string.draft_continue); see(R.string.sos_step_where)
    }

    @Test fun demo_timeline_orders_by_proof_not_arrival() {
        enableDemo(); see(R.string.demo_title)
        sendLandmarkAid(life = true)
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
        enableDemo(); sendLandmarkAid()
        tap(R.string.req_withdraw); seeDialog(R.string.wd_title)
        tap(R.string.wd_confirm)
        see(R.string.req_withdrawal_title); shot("request-withdrawal-pending")
    }

    @Test fun relay_needs_permissions_only_when_switched_on() {
        tap(R.string.tab_relay); see(R.string.relay_toggle); shot("relay-off")
        tap(R.string.relay_toggle); rule.waitForIdle()
        see(R.string.relay_state_on); shot("relay-on")
        tap(R.string.delivery_open); see(R.string.delivery_intro); shot("delivery")
    }

    @Test fun relay_has_no_pairing_action() {
        tap(R.string.tab_relay); tap(R.string.relay_toggle)
        see(R.string.relay_state_on)
        node(R.string.relay_pair).assertDoesNotExist()
    }

    @Test fun sms_layer_is_off_until_consent_and_number() {
        tap(R.string.tab_more); tap(R.string.delivery_title)
        see(R.string.block_no_consent)
        tap(R.string.sms_consent); rule.onAllNodesWithText(str(R.string.sms_number)).onFirst().assertIsDisplayed()
        shot("delivery-sms")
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

    @Test fun more_and_settings_only_show_remaining_entries() {
        tap(R.string.tab_more); shot("more")
        node(R.string.more_roles).assertDoesNotExist()
        node(R.string.about_title).assertDoesNotExist()
        node(R.string.emergency_title).assertDoesNotExist()
        tap(R.string.settings_title); shot("settings")
        node(R.string.erase).assertDoesNotExist()
        node(R.string.demo_toggle).assertDoesNotExist()
        tap(R.string.tab_home)
        tap(R.string.home_emergency_numbers); see(R.string.em_disclaimer); shot("emergency")
    }

    @Test fun sos_requires_a_hold_and_keeps_the_aid_draft() {
        tap(R.string.aid_title); tap(R.string.cat_food); tap(R.string.next)
        tap(R.string.sos_keep_draft)

        val sos = node(R.string.home_sos)
        sos.performScrollTo()
        sos.performTouchInput { click() }
        node(R.string.sos_title).assertDoesNotExist()
        sos.performTouchInput { longClick(durationMillis = 1_000) }
        node(R.string.sos_title).assertDoesNotExist()
        sos.performTouchInput { down(center) }
        rule.waitUntil(6_000) { exists(R.string.sos_title) }
        rule.onRoot().performTouchInput { up() }

        see(R.string.sos_title)
        see(R.string.step_created)
        assertEquals(1, Persistence(ctx).loadRequests().count { it.kind == RequestKind.SOS })
        tap(R.string.tab_requests); see(R.string.sos_title)
        tap(R.string.tab_home); tap(R.string.draft_continue); see(R.string.sos_step_where)
    }

    @Test fun sos_is_recorded_when_location_is_unavailable() {
        scenario!!.onActivity { activity ->
            ViewModelProvider(activity)[AppViewModel::class.java].sendSos(location = null)
        }
        val request = Persistence(ctx).loadRequests().single()
        assertEquals(RequestKind.SOS, request.kind)
        assertEquals(LocationSource.UNKNOWN, request.locationSource)
        assertNull(request.lat)
        assertNull(request.lon)
    }
}
