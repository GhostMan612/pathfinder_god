// ============================================================
// As Above, So Below. As Within, So Without.
// The Future Dictates the Past and the Past is Always Present.
// ============================================================

package com.pathfindergod.spoke

import android.Manifest
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.animation.Crossfade
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat
import androidx.core.splashscreen.SplashScreen.Companion.installSplashScreen
import androidx.core.view.WindowCompat
import com.pathfindergod.spoke.ui.launch.LaunchScreen
import com.pathfindergod.spoke.ui.navigation.NavigationShell
import com.pathfindergod.spoke.ui.pit.PitFrameGovernor
import com.pathfindergod.spoke.ui.theme.PathfinderGodTheme

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        // Layers 1 + 2 (HuntingDog P6 template): the manifest applies
        // Theme.PathfinderGod.Splash to this activity. installSplashScreen()
        // hands the system splash to the compat library (backport to
        // minSdk 26) and swaps the activity theme to Theme.PathfinderGod via
        // postSplashScreenTheme. No keep-on-screen condition: first frame is
        // fast and a forced hold risks a stuck splash; the launch
        // composable below is the bounded brand moment instead.
        val splashScreen = installSplashScreen()
        splashScreen.setOnExitAnimationListener { provider ->
            provider.view.animate()
                .alpha(0f)
                .setDuration(300L)
                .withEndAction { provider.remove() }
                .start()
        }
        super.onCreate(savedInstanceState)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU &&
            ContextCompat.checkSelfPermission(this, Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED
        ) {
            ActivityCompat.requestPermissions(this, arrayOf(Manifest.permission.POST_NOTIFICATIONS), 0)
        }
        WindowCompat.setDecorFitsSystemWindows(window, false)
        PitFrameGovernor.bind(this)
        setContent {
            PathfinderGodTheme {
                var showLaunch by remember { mutableStateOf(true) }
                Crossfade(targetState = showLaunch, label = "launch_fade") { launching ->
                    if (launching) {
                        LaunchScreen(onDone = { showLaunch = false })
                    } else {
                        NavigationShell()
                    }
                }
            }
        }
    }

    override fun onResume() {
        PitFrameGovernor.onHostResume()
        super.onResume()
    }

    override fun onPause() {
        PitFrameGovernor.onHostPause()
        super.onPause()
    }

    override fun onDestroy() {
        PitFrameGovernor.release(this)
        super.onDestroy()
    }
}
