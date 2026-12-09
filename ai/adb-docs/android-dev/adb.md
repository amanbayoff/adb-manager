<!-- Manba: https://developer.android.com/tools/adb | Olingan: 2026-12-09 | O'zgartirilmagan (HTML'dan Markdown'ga o'tkazilgan) -->

# Android Debug Bridge (adb) Stay organized with collections Save and categorize content based on your preferences.

Android Debug Bridge (`adb`) is a versatile command-line tool that lets you communicate with a device. The `adb` command facilitates a variety of device actions, such as installing and debugging apps. `adb` provides access to a Unix shell that you can use to run a variety of commands on a device. It is a client-server program that includes three components:

- **A client**, which sends commands. The client runs on your development machine. You can invoke a client from a command-line terminal by issuing an `adb` command.
- **A daemon (adbd)**, which runs commands on a device. The daemon runs as a background process on each device.
- **A server**, which manages communication between the client and the daemon. The server runs as a background process on your development machine.

`adb` is included in the Android SDK Platform Tools package. Download this package with the [SDK Manager](/studio/intro/update#sdk-manager), which installs it at `android_sdk``/platform-tools/`. If you want the standalone Android SDK Platform Tools package, [download it here](/studio/releases/platform-tools).

For information on connecting a device for use over `adb`, including how to use the Connection Assistant to troubleshoot common problems, see [Run apps on a hardware device](/studio/run/device).

## Android CLI

<a href="/tools/agents" class="android-skills-card-github-link android-cli-card-download-link" target="_blank" aria-label="Download the Android CLI">Download the Android CLI</a>

### Try Android CLI to communicate with a device

Try [Android CLI](/tools/agents) if you're not using Android Studio or prefer to do things from the command line.

For example, use the [`android run`](/tools/agents/android-cli/commands/run) or [`screen capture`](/tools/agents/android-cli/commands/screen_capture) commands when you need to deploy and interact with an app on a device from the command line.

``` devsite-click-to-copy
android [install|run|screen capture|layout]
```

## How adb works

When you start an `adb` client, the client first checks whether there is an `adb` server process already running. If there isn't, it starts the server process. When the server starts, it binds to local TCP port 5037 and listens for commands sent from `adb` clients.

**Note:** All `adb` clients use port 5037 to communicate with the `adb` server.

The server then sets up connections to all running devices. It locates emulators by scanning odd-numbered ports in the range 5555 to 5585, which is the range used by the first 16 emulators. Where the server finds an `adb` daemon (adbd), it sets up a connection to that port.

Each emulator uses a pair of sequential ports — an even-numbered port for console connections and an odd-numbered port for `adb` connections. For example:

Emulator 1, console: 5554
Emulator 1, `adb`: 5555
Emulator 2, console: 5556
Emulator 2, `adb`: 5557
and so on.

As shown, the emulator connected to `adb` on port 5555 is the same as the emulator whose console listens on port 5554.

Once the server has set up connections to all devices, you can use `adb` commands to access those devices. Because the server manages connections to devices and handles commands from multiple `adb` clients, you can control any device from any client or from a script.

## Enable adb debugging on your device

To use adb with a device connected over USB, you must enable **USB debugging** in the device system settings, under **Developer options**. On Android 4.2 (API level 17) and higher, the **Developer options** screen is hidden by default. To make it visible, [enable Developer options.](/studio/debug/dev-options#enable)

You can now connect your device with USB. You can verify that your device is connected by executing `adb devices` from the `android_sdk``/platform-tools/` directory. If connected, you'll see the device name listed as a "device."

**Note:** When you connect a device running Android 4.2.2 (API level 17) or higher, the system shows a dialog asking whether to accept an RSA key that allows debugging through this computer. This security mechanism protects user devices because it ensures that USB debugging and other adb commands cannot be executed unless you're able to unlock the device and acknowledge the dialog.

For more information about connecting to a device over USB, read [Run apps on a hardware device](/studio/run/device).

<span id="wireless-adb-android-11"></span>

## Connect to a device over Wi-Fi

**Note:** The instructions below do not apply to Wear devices running Android 11 (API level 30). See the guide to [debugging a Wear OS app](/training/wearables/get-started/debugging#wifi-debugging) for more information.

Android 11 (API level 30) and higher support deploying and debugging your app wirelessly from your workstation using Android Debug Bridge (adb). For example, you can deploy your debuggable app to multiple remote devices without ever needing to physically connect your device via USB. This eliminates the need to deal with common USB connection issues, such as driver installation.

Android 17, alongside [adb 37.0.0](/tools/releases/platform-tools) introduces adb Wi-Fi 2.0 which solves many of the usability issues with the previous version. Notably, the device will automatically connect to the workstation when the device connects to a wireless debugging trusted network.

Before you begin using wireless debugging, do the following:

- Ensure that your workstation and device are connected to the same wireless network.

- Ensure that your device is running Android 11 (API level 30) or higher for phone or Android 13 (API level 33) or higher for TV and WearOS. For more information, see [Check & update your Android version](https://support.google.com/android/answer/7680439).

- On your workstation, update to the latest version of the [SDK Platform Tools](/tools/releases/platform-tools).

To use wireless debugging, you must pair your device to your workstation using a QR code or a pairing code. Your workstation and device must be connected to the same wireless network. To pair to your device, follow these steps:

**Note:** You only need to pair your device to your workstation once. The device will remain paired with your workstation until you explicitly forget it or revoke adb debugging authorizations on your device. The device and the workstation will automatically connect when they are on the same network.

1.  [Enable developer options](/studio/debug/dev-options#enable) on your device.

2.  On your device, tap **Wireless debugging**:

    <figure>
    <img src="/static/studio/images/run/adb_wifi-wireless_debugging_prompt.png" class="screenshot" alt="Screenshot of a pixel phone showing the Wireless debugging prompt." />
    <strong>Figure 1.</strong> The <strong>Wireless debugging prompt</strong> on a Google Pixel phone.
    </figure>

3.  Allow wireless debugging on your network. Note that clicking the **always allow on this network** checkbox makes the network a trusted wireless debugging network. Your device will always allow wireless debugging on this network as soon as the device connects to the network.

    <figure>
    <img src="/static/studio/images/run/adb_wifi-wireless_debugging_setting.png" class="screenshot" alt="Screenshot of a Google Pixel phone showing the Wireless debugging systems setting." />
    <strong>Figure 2.</strong> The <strong>Wireless debugging</strong> setting on a Google Pixel phone.
    </figure>

    **Note:** Android Studio users can pair their device with a QR code, select **Pair device with QR code** and scan the QR code obtained from the [Pair devices over Wi-Fi dialog](/studio/run/device#wireless) in Android Studio.

4.  On your device, select **Pair using pairing code** and take note of the IP address, port number, and pairing code displayed on the device.

5.  On your workstation, open a terminal window and navigate to `android_sdk/platform-tools`.

6.  On your workstation's terminal, run `adb pair ipaddr:port`. Use the IP address and port number from above.

7.  When prompted, enter the pairing code, as shown below.

    <figure>
    <img src="/static/studio/images/run/adb_wifi-cmd_line_pairing.png" class="screenshot" alt="Screenshot of pairing on the command line." />
    <strong>Figure 3.</strong> A message indicates that your device has been successfully paired.
    </figure>

8.  After your device is paired, [verify that your device is connected.](/tools/adb#devicestatus) You can now use your device wirelessly similar to how you would with a USB connection.

    To unpair your workstation, navigate to **Wireless debugging** on your device. Tap your workstation name under **Paired devices** and select **Forget**. Alternatively, you can click the **Revoke adb debugging authorizations** on your device Settings page to unapair your workstation and all other previously paired workstations.

9.  If you want to quickly turn on and off wireless debugging, you can use the [Quick settings developer tiles](/studio/debug/dev-options#general) for **Wireless debugging**, found in **Developer Options** \> **Quick settings developer tiles**.

    <figure>
    <img src="/static/studio/images/run/adb_wifi-quick_settings.png" class="screenshot" alt="Screenshot of Quick settings developer tiles from a Google Pixel phone." />
    <strong>Figure 4.</strong> The <strong>Quick settings developer tiles</strong> setting lets you quickly turn wireless debugging on and off.
    </figure>

### Resolve wireless connection issues

If you are having issues connecting to your device wirelessly, try the following troubleshooting steps to resolve the issue.

#### Check whether your workstation and device meet the prerequisites

Check that the workstation and device meet the prerequisites listed at the [beginning of this section](/tools/adb#wireless-adb-android-11).

#### Check whether the adb setup on your workstation is correct

To verify that your ADB setup on your workstation is correct, open a terminal on your workstation and enter `adb server-status`. Verify that the output shows the following:

- **`version: "37.0.0"` or higher:** If this is not the case, download the latest version of the [SDK Platform Tools](/tools/releases/platform-tools).
- **`mdns_enabled: true`**: If this is set to `false`, then adb won't be able to automatically discover devices on your network. To resolve this issue, you must set the `ADB_MDNS` environment variable to `1` and then restart the adb server by running `adb kill-server` and then `adb start-server`.
- **`mdns_backend: LIBADBMDNS`**: If this is not the case, then adb is using an obsolete library to automatically discover devices on your network. To resolve this issue, you must set the `ADB_MDNS_OPENSCREEN` environment variable to `0` and then restart the adb server by running `adb kill-server` and then `adb start-server`.

#### Check whether your network supports mDNS

adb relies on mDNS to automatically discover and connect to paired devices. To check whether your network supports mDNS, do the following:

1.  On your device, enable wireless debugging as described in the [Connect to a device over Wi-Fi](#wireless-adb-android-11) section.

2.  On your workstation, open a terminal and enter `adb mdns track-services --proto-text`.

3.  Verify that the output isn't empty and contains a tls service with the IP address and port number of your device. If the output is empty, then your network does not support mDNS. Example output:

    ``` none
    tls {
      service {
        instance: "adb-35121FDJH000R8-xyMD0H"
        service: "_adb-tls-connect._tcp"
        ipv4: "192.168.84.23"
        ipv6: "fe80:0:0:0:fc7a:299d:8d38:6c1c"
        port: 37895
        product_model: "Pixel 8"
        build_version_sdk_full: "37.0"
        given_name: "sherifeid Pixel"
        serial: "35121FDJH000R8"
        mdns_service_version: "2.0"
        hostname: "Android_CXUKYJY1.local"
      }
    }

    ```

#### Check whether your device supports ADB Wi-Fi 2.0

**Note:** ADB Wi-Fi 2.0 is supported on Android 17 and higher.

To check whether your device supports ADB Wi-Fi 2.0, do the following:

1.  On your device, enable wireless debugging as described in the [Connect to a device over Wi-Fi](#wireless-adb-android-11) section.

2.  On your workstation, open a terminal and enter `adb mdns track-services --proto-text`.

3.  Verify that the output contains `mdns_service_version: "2.0"` or higher. If this is not the case, then your device is not running Android 17 or higher and doesn't support ADB Wi-Fi 2.0. To update to Android 17 or higher, check whether your device has any pending system updates. [Check & update your Android version](https://support.google.com/android/answer/7680439).

#### Report a new issue

If you are still having issues connecting to your device wirelessly, you can report [a new issue](https://issuetracker.google.com/issues/new?component=192795&template=1310483). Please ensure that you provide the following information in your report:

- **The logs from your device:** Reproduce the issue and attach the [device logs](/studio/debug/bug-report)
- **The logs from adb on your workstation:**
  1.  **Set the environment variable** `ADB_TRACE=all`.
  2.  **Restart the adb server** by running `adb kill-server` and then `adb start-server`.
  3.  **Reproduce the issue.**
  4.  **Locate the log files:** Run `adb server-status` and attach the log file referenced in the output `log_absolute_path`.

## Connect wirelessly with a device after an initial USB connection (only option available on Android 10 and lower)

**Note:** This workflow is applicable also to Android 11 (and higher), the caveat being that it also involves an \*initial\* connection over physical USB.

**Note:** The following instructions do not apply to Wear devices running Android 10 (API level 29) or lower. See the guide about [debugging a Wear OS app](/training/wearables/get-started/debugging#wifi-debugging) for more information.

`adb` usually communicates with the device over USB, but you can also use `adb` over Wi-Fi. To connect a device running Android 10 (API level 29) or lower, follow these initial steps over USB:

1.  Connect your Android device and `adb` host computer to a common Wi-Fi network.

2.  Connect the device to the host computer with a USB cable.

3.  Set the target device to listen for a TCP/IP connection on port 5555:

    ``` none
    adb tcpip 5555
    ```

4.  Disconnect the USB cable from the target device.

5.  Find the IP address of the Android device. For example, on a Nexus device, you can find the IP address at **Settings** \> **About tablet** (or **About phone**) \> **Status** \> **IP address**.

6.  Connect to the device by its IP address:

    ``` none
    adb connect device_ip_address:5555
    ```

7.  Confirm that your host computer is connected to the target device:

    ``` none
    $ adb devices
    List of devices attached
    device_ip_address:5555 device
    ```

Your device is now connected to `adb`.

If the `adb` connection to your device is lost:

- Make sure that your host is still connected to the same Wi-Fi network as your Android device.

- Reconnect by executing the `adb connect` step again.

- If that doesn't work, reset your `adb` host:

  ``` none
  adb kill-server
  ```

  Then start over from the beginning.

## Query for devices

Before issuing `adb` commands, it is helpful to know what device instances are connected to the `adb` server. Generate a list of attached devices using the `devices` command:

``` none
  adb devices -l

```

In response, `adb` prints this status information for each device:

- **Serial number:** `adb` creates a string to uniquely identify the device by its port number. Here's an example serial number: `emulator-5554`
- **State:** The connection state of the device can be one of the following:
  - `offline`: The device is not connected to `adb` or is not responding.
  - `device`: The device is connected to the `adb` server. Note that this state does not imply that the Android system is fully booted and operational, because the device connects to `adb` while the system is still booting. After boot-up, this is the normal operational state of a device.
  - `no device`: There is no device connected.
- **Description:** If you include the `-l` option, the `devices` command tells you what the device is. This information is helpful when you have multiple devices connected so that you can tell them apart.

The following example shows the `devices` command and its output. There are three devices running. The first two lines in the list are emulators, and the third line is a hardware device that is attached to the computer.

``` none
$ adb devices
List of devices attached
emulator-5556 device product:sdk_google_phone_x86_64 model:Android_SDK_built_for_x86_64 device:generic_x86_64
emulator-5554 device product:sdk_google_phone_x86 model:Android_SDK_built_for_x86 device:generic_x86
0a388e93      device usb:1-1 product:razor model:Nexus_7 device:flo
```

### Emulator not listed

The `adb devices` command has a corner-case command sequence that causes running emulators to not show up in the `adb devices` output even though the emulators are visible on your desktop. This happens when *all* of the following conditions are true:

- The `adb` server is not running.
- You use the `emulator` command with the `-port` or `-ports` option with an odd-numbered port value between 5554 and 5584.
- The odd-numbered port you chose is not busy, so the port connection can be made at the specified port number — or, if it is busy, the emulator switches to another port that meets the requirements in 2.
- You start the `adb` server after you start the emulator.

One way to avoid this situation is to let the emulator choose its own ports and to run no more than 16 emulators at once. Another way is to always start the `adb` server before you use the `emulator` command, as explained in the following examples.

**Example 1:** In the following command sequence, the `adb devices` command starts the `adb` server, but the list of devices does not appear.

Stop the `adb` server and enter the following commands in the order shown. For the AVD name, provide a valid AVD name from your system. To get a list of AVD names, type `emulator -list-avds`. The `emulator` command is in the `android_sdk``/tools` directory.

``` none
$ adb kill-server
$ emulator -avd Nexus_6_API_25 -port 5555
$ adb devices

List of devices attached
* daemon not running. starting it now on port 5037 *
* daemon started successfully *
```

**Example 2:** In the following command sequence, `adb devices` displays the list of devices because the `adb` server was started first.

To see the emulator in the `adb devices` output, stop the `adb` server, and then start it again after using the `emulator` command and before using the `adb devices` command, as follows:

``` none
$ adb kill-server
$ emulator -avd Nexus_6_API_25 -port 5557
$ adb start-server
$ adb devices

List of devices attached
emulator-5557 device
```

For more information about emulator command-line options, see [Command-Line startup options](/studio/run/emulator-commandline#startup-options).

## Send commands to a specific device

If multiple devices are running, you must specify the target device when you issue the `adb` command. To specify the target, follow these steps:

1.  Use the `devices` command to get the serial number of the target.
2.  Once you have the serial number, use the `-s` option with the `adb` commands to specify the serial number.
    1.  If you're going to issue a lot of `adb` commands, you can set the `$ANDROID_SERIAL` environment variable to contain the serial number instead.
    2.  If you use both `-s` and `$ANDROID_SERIAL`, `-s` overrides `$ANDROID_SERIAL`.

In the following example, the list of attached devices is obtained, and then the serial number of one of the devices is used to install the `helloWorld.apk` on that device:

``` none
$ adb devices
List of devices attached
emulator-5554 device
emulator-5555 device
0.0.0.0:6520  device

# To install on emulator-5555
$ adb -s emulator-5555 install helloWorld.apk
# To install on 0.0.0.0:6520
$ adb -s 0.0.0.0:6520 install helloWorld.apk
```

**Note:** If you issue a command without specifying a target device when multiple devices are available, `adb` displays an error "adb: more than one device/emulator".

If you have multiple devices available but only one is an emulator, use the `-e` option to send commands to the emulator. If there are multiple devices but only one hardware device attached, use the `-d` option to send commands to the hardware device.

## Install an app

You can use `adb` to install an APK on an emulator or connected device with the `install` command:

``` none
adb install path_to_apk
```

You must use the `-t` option with the `install` command when you install a test APK. For more information, see [`-t`](#-t-option).

To install multiple APKs use `install-multiple`. This is useful if you download all the APKs for a specific device for your app from the Play Console and want to install them on an emulator or physical device.

For more information about how to create an APK file that you can install on an emulator/device instance, see [Build and run your app](/studio/run).

**Note:** If you are using Android Studio, you do not need to use `adb` directly to install your app on the emulator or device. Instead, Android Studio handles the packaging and installation of the app for you.

## Set up port forwarding

Use the `forward` command to set up arbitrary port forwarding, which forwards requests on a specific host port to a different port on a device. The following example sets up forwarding of host port 6100 to device port 7100:

``` none
adb forward tcp:6100 tcp:7100
```

The following example sets up forwarding of host port 6100 to local:logd:

``` none
adb forward tcp:6100 local:logd
```

This could be useful if you are trying to detemine what is being sent to a given port on the device. All received data will be written to the system-logging daemon and displayed in the device logs.

## Copy files to and from a device

Use the `pull` and `push` commands to copy files to and from a device. Unlike the `install` command, which only copies an APK file to a specific location, the `pull` and `push` commands let you copy arbitrary directories and files to any location in a device.

To copy a file or directory and its sub-directories *from* the device, do the following:

``` none
adb pull remote local
```

To copy a file or directory and its sub-directories *to* the device, do the following:

``` none
adb push local remote
```

Replace `local` and `remote` with the paths to the target files/directory on your development machine (local) and on the device (remote). For example:

``` none
adb push myfile.txt /sdcard/myfile.txt
```

## Stop the adb server

In some cases, you might need to terminate the `adb` server process and then restart it to resolve the problem. For example, this could be the case if `adb` does not respond to a command.

To stop the `adb` server, use the `adb kill-server` command. You can then restart the server by issuing any other `adb` command.

<span id="commandsummary"></span>

## Issue adb commands

Issue `adb` commands from a command line on your development machine or from a script using the following:

``` none
adb [-d | -e | -s serial_number] command
```

If there's only one emulator running or only one device connected, the `adb` command is sent to that device by default. If multiple emulators are running and/or multiple devices are attached, you need to use the `-d`, `-e`, or `-s` option to specify the target device to which the command should be directed.

You can see a detailed list of all supported `adb` commands using the following command:

``` none
adb --help
```

## Issue shell commands

You can use the `shell` command to issue device commands through `adb` or to start an interactive shell. To issue a single command, use the `shell` command like this:

``` none
adb [-d |-e | -s serial_number] shell shell_command
```

To start an interactive shell on a device, use the `shell` command like this:

``` none
adb [-d | -e | -s serial_number] shell
```

To exit an interactive shell, press `Control+D` or type `exit`.

Android provides most of the usual Unix command-line tools. For a list of available tools, use the following command:

``` none
adb shell ls /system/bin
```

Help is available for most of the commands via the `--help` argument. Many of the shell commands are provided by <a href="http://landley.net/toybox/" class="external-link">toybox</a>. General help applicable to all toybox commands is available via `toybox --help`.

With Android Platform Tools 23 and higher, `adb` handles arguments the same way that the `ssh(1)` command does. This change has fixed a lot of problems with <a href="https://en.wikipedia.org/wiki/Code_injection#Shell_injection" class="external-link">command injection</a> and makes it possible to safely execute commands that contain shell <a href="https://en.wikipedia.org/wiki/Metacharacter" class="external-link">metacharacters</a>, such as `adb install Let\'sGo.apk`. This change means that the interpretation of any command that contains shell metacharacters has also changed.

For example, `adb shell setprop ``key`` '``two words``'` is now an error, because the quotes are swallowed by the local shell, and the device sees `adb shell setprop key two words`. To make the command work, quote twice, once for the local shell and once for the remote shell, as you do with `ssh(1)`. For example, `adb shell setprop ``key`` "'``two words``'" ` works because the local shell takes the outer level of quoting and the device still sees the inner level of quoting: `setprop key 'two words'`. Escaping is also an option, but quoting twice is usually easier.

See also [Logcat command-line tool](/studio/command-line/logcat), which is useful for monitoring the system log.

### Call activity manager

Within an `adb` shell, you can issue commands with the activity manager (`am`) tool to perform various system actions, such as start an activity, force-stop a process, broadcast an intent, modify the device screen properties, and more.

While in a shell, the `am` syntax is:

``` none
am command
```

You can also issue an activity manager command directly from `adb` without entering a remote shell. For example:

``` none
adb shell am start -a android.intent.action.VIEW
```

**Table 1.** Available activity manager commands

<table>
<colgroup>
<col style="width: 50%" />
<col style="width: 50%" />
</colgroup>
<thead>
<tr class="header">
<th>Command</th>
<th>Description</th>
</tr>
</thead>
<tbody>
<tr class="odd">
<td><code translate="no" dir="ltr">start [</code><var translate="no">options</var><code translate="no" dir="ltr">] </code><var translate="no">intent</var></td>
<td>Start an <a href="/reference/android/app/Activity"><code translate="no" dir="ltr">Activity</code></a> specified by <var translate="no">intent</var>.
<p>See the <a href="#IntentSpec">Specification for intent arguments</a>.</p>
<p>Options are:</p>
<ul>
<li><code translate="no" dir="ltr">-D</code>: Enable debugging.</li>
<li><code translate="no" dir="ltr">-W</code>: Wait for launch to complete.</li>
<li><code translate="no" dir="ltr">--start-profiler </code><var translate="no">file</var>: Start profiler and send results to <var translate="no">file</var>.</li>
<li><code translate="no" dir="ltr">-P </code><var translate="no">file</var>: Like <code translate="no" dir="ltr">--start-profiler</code>, but profiling stops when the app goes idle.</li>
<li><code translate="no" dir="ltr">-R </code><var translate="no">count</var>: Repeat the activity launch <var translate="no">count</var> times. Prior to each repeat, the top activity will be finished.</li>
<li><code translate="no" dir="ltr">-S</code>: Force stop the target app before starting the activity.</li>
<li><code translate="no" dir="ltr">--opengl-trace</code>: Enable tracing of OpenGL functions.</li>
<li><code translate="no" dir="ltr">--user </code><var translate="no">user_id</var><code translate="no" dir="ltr"> | current</code>: Specify which user to run as; if not specified, then run as the current user.</li>
<li><code translate="no" dir="ltr">--debug-link</code>: (Android 17 and higher) Diagnose URL and intent resolution for app links, printing matched manifest intent filters and Dynamic App Link rules.</li>
</ul></td>
</tr>
<tr class="even">
<td><code translate="no" dir="ltr"> startservice [</code><var translate="no">options</var><code translate="no" dir="ltr">] </code><var translate="no">intent</var><code translate="no" dir="ltr"> </code></td>
<td>Start the <a href="/reference/android/app/Service"><code translate="no" dir="ltr">Service</code></a> specified by <var translate="no">intent</var>.
<p>See the <a href="#IntentSpec">Specification for intent arguments</a>.</p>
<p>Options are:</p>
<ul>
<li><code translate="no" dir="ltr">--user </code><var translate="no">user_id</var><code translate="no" dir="ltr"> | current</code>: Specify which user to run as. If not specified, then run as the current user.</li>
</ul></td>
</tr>
<tr class="odd">
<td><code translate="no" dir="ltr"> force-stop </code><var translate="no">package</var><code translate="no" dir="ltr"> </code></td>
<td>Force-stop everything associated with <var translate="no">package</var>.</td>
</tr>
<tr class="even">
<td><code translate="no" dir="ltr"> kill [</code><var translate="no">options</var><code translate="no" dir="ltr">] </code><var translate="no">package</var><code translate="no" dir="ltr"> </code></td>
<td>Kill all processes associated with <var translate="no">package</var>. This command kills only processes that are safe to kill and that will not impact the user experience.
<p>Options are:</p>
<ul>
<li><code translate="no" dir="ltr">--user </code><var translate="no">user_id</var><code translate="no" dir="ltr"> | all | current</code>: Specify which user's processes to kill. If not specified, then kill all users' processes.</li>
</ul></td>
</tr>
<tr class="odd">
<td><code translate="no" dir="ltr"> kill-all </code></td>
<td>Kill all background processes.</td>
</tr>
<tr class="even">
<td><code translate="no" dir="ltr"> broadcast [</code><var translate="no">options</var><code translate="no" dir="ltr">] </code><var translate="no">intent</var><code translate="no" dir="ltr"> </code></td>
<td>Issue a broadcast intent.
<p>See the <a href="#IntentSpec">Specification for intent arguments</a>.</p>
<p>Options are:</p>
<ul>
<li><code translate="no" dir="ltr">[--user </code><var translate="no">user_id</var><code translate="no" dir="ltr"> | all | current]</code>: Specify which user to send to. If not specified, then send to all users.</li>
</ul></td>
</tr>
<tr class="odd">
<td><code translate="no" dir="ltr"> instrument [</code><var translate="no">options</var><code translate="no" dir="ltr">] </code><var translate="no">component</var><code translate="no" dir="ltr"> </code></td>
<td>Start monitoring with an <a href="/reference/android/app/Instrumentation"><code translate="no" dir="ltr">Instrumentation</code></a> instance. Typically the target <var translate="no">component</var> is the form <var translate="no">test_package</var><code translate="no" dir="ltr">/</code><var translate="no">runner_class</var>.
<p>Options are:</p>
<ul>
<li><code translate="no" dir="ltr">-r</code>: Print raw results (otherwise decode <var translate="no">report_key_streamresult</var>). Use with <code translate="no" dir="ltr">[-e perf true]</code> to generate raw output for performance measurements.</li>
<li><code translate="no" dir="ltr">-e </code><var translate="no">name</var><code translate="no" dir="ltr"> </code><var translate="no">value</var>: Set argument <var translate="no">name</var> to <var translate="no">value</var>. For test runners a common form is <code translate="no" dir="ltr"> -e </code><var translate="no">testrunner_flag</var><code translate="no" dir="ltr"> </code><var translate="no">value</var><code translate="no" dir="ltr">[,</code><var translate="no">value</var><code translate="no" dir="ltr">...]</code>.</li>
<li><code translate="no" dir="ltr">-p </code><var translate="no">file</var>: Write profiling data to <var translate="no">file</var>.</li>
<li><code translate="no" dir="ltr">-w</code>: Wait for instrumentation to finish before returning. Required for test runners.</li>
<li><code translate="no" dir="ltr">--no-window-animation</code>: Turn off window animations while running.</li>
<li><code translate="no" dir="ltr">--user </code><var translate="no">user_id</var><code translate="no" dir="ltr"> | current</code>: Specify which user instrumentation runs in. If not specified, run in the current user.</li>
</ul></td>
</tr>
<tr class="even">
<td><code translate="no" dir="ltr"> profile start </code><var translate="no">process</var><code translate="no" dir="ltr"> </code><var translate="no">file</var><code translate="no" dir="ltr"> </code></td>
<td>Start profiler on <var translate="no">process</var>, write results to <var translate="no">file</var>.</td>
</tr>
<tr class="odd">
<td><code translate="no" dir="ltr"> profile stop </code><var translate="no">process</var><code translate="no" dir="ltr"> </code></td>
<td>Stop profiler on <var translate="no">process</var>.</td>
</tr>
<tr class="even">
<td style="white-space: nowrap"><code translate="no" dir="ltr"> dumpheap [</code><var translate="no">options</var><code translate="no" dir="ltr">] </code><var translate="no">process</var><code translate="no" dir="ltr"> </code><var translate="no">file</var><code translate="no" dir="ltr"> </code></td>
<td>Dump the heap of <var translate="no">process</var>, write to <var translate="no">file</var>.
<p>Options are:</p>
<ul>
<li><code translate="no" dir="ltr">--user [</code><var translate="no">user_id</var><code translate="no" dir="ltr"> | current]</code>: When supplying a process name, specify the user of the process to dump. If not specified, the current user is used.</li>
<li><code translate="no" dir="ltr">-b [| png | jpg | webp]</code>: Dump bitmaps from graphics memory (API level 35 and above). Optionally specify the format to dump in (PNG by default).</li>
<li><code translate="no" dir="ltr">-n</code>: Dump native heap instead of managed heap.</li>
</ul></td>
</tr>
<tr class="odd">
<td style="white-space: nowrap"><code translate="no" dir="ltr"> dumpbitmaps [</code><var translate="no">options</var><code translate="no" dir="ltr">] [-p </code><var translate="no">process</var><code translate="no" dir="ltr">] </code></td>
<td>Dump bitmap information from <var translate="no">process</var> (API level 36 and above).
<p>Options are:</p>
<ul>
<li><code translate="no" dir="ltr">-d|--dump [</code><var translate="no">format</var><code translate="no" dir="ltr">]</code>: dump bitmap contents in the specified <var translate="no">format</var>, which can be one of <code translate="no" dir="ltr">png</code>, <code translate="no" dir="ltr">jpg</code>, or <code translate="no" dir="ltr">webp</code>, default to <code translate="no" dir="ltr">png</code> if none is specified. A zip file <code translate="no" dir="ltr">dumpbitmaps-&lt;time&gt;.zip</code> will be created with the bitmaps.</li>
<li><code translate="no" dir="ltr">-p </code><var translate="no">process</var>: dump bitmaps from <var translate="no">process</var>, multiple <code translate="no" dir="ltr">-p </code><var translate="no">process</var> can be specified.</li>
</ul>
If no <var translate="no">process</var> is specified, bitmaps from all processes will be dumped.</td>
</tr>
<tr class="even">
<td><code translate="no" dir="ltr"> set-debug-app [</code><var translate="no">options</var><code translate="no" dir="ltr">] </code><var translate="no">package</var><code translate="no" dir="ltr"> </code></td>
<td>Set app <var translate="no">package</var> to debug.
<p>Options are:</p>
<ul>
<li><code translate="no" dir="ltr">-w</code>: Wait for debugger when app starts.</li>
<li><code translate="no" dir="ltr">--persistent</code>: Retain this value.</li>
</ul></td>
</tr>
<tr class="odd">
<td><code translate="no" dir="ltr"> clear-debug-app </code></td>
<td>Clear the package previous set for debugging with <code translate="no" dir="ltr">set-debug-app</code>.</td>
</tr>
<tr class="even">
<td><code translate="no" dir="ltr"> monitor [</code><var translate="no">options</var><code translate="no" dir="ltr">] </code></td>
<td>Start monitoring for crashes or ANRs.
<p>Options are:</p>
<ul>
<li><code translate="no" dir="ltr">--gdb</code>: Start <code translate="no" dir="ltr">gdbserv</code> on the given port at crash/ANR.</li>
</ul></td>
</tr>
<tr class="odd">
<td><code translate="no" dir="ltr"> screen-compat {on | off} </code><var translate="no">package</var><code translate="no" dir="ltr"> </code></td>
<td>Control <a href="/guide/practices/screen-compat-mode">screen compatibility</a> mode of <var translate="no">package</var>.</td>
</tr>
<tr class="even">
<td><code translate="no" dir="ltr"> display-size [reset | </code><var translate="no">width</var><code translate="no" dir="ltr">x</code><var translate="no">height</var><code translate="no" dir="ltr">] </code></td>
<td>Override device display size. This command is helpful for testing your app across different screen sizes by mimicking a small screen resolution using a device with a large screen, and vice versa.
<p>Example:<br />
<code translate="no" dir="ltr">am display-size 1280x800</code></p></td>
</tr>
<tr class="odd">
<td><code translate="no" dir="ltr"> display-density </code><var translate="no">dpi</var><code translate="no" dir="ltr"> </code></td>
<td>Override device display density. This command is helpful for testing your app across different screen densities by mimicking a high-density screen environment using a low-density screen, and vice versa.
<p>Example:<br />
<code translate="no" dir="ltr">am display-density 480</code></p></td>
</tr>
<tr class="even">
<td><code translate="no" dir="ltr"> to-uri </code><var translate="no">intent</var><code translate="no" dir="ltr"> </code></td>
<td>Print the given intent specification as a URI.
<p>See the <a href="#IntentSpec">Specification for intent arguments</a>.</p></td>
</tr>
<tr class="odd">
<td><code translate="no" dir="ltr"> to-intent-uri </code><var translate="no">intent</var><code translate="no" dir="ltr"> </code></td>
<td>Print the given intent specification as an <code translate="no" dir="ltr">intent:</code> URI.
<p>See the <a href="#IntentSpec">Specification for intent arguments</a>.</p></td>
</tr>
<tr class="even">
<td><code translate="no" dir="ltr"> memory-limiter </code><var translate="no">subcommand</var><code translate="no" dir="ltr"> [</code><var translate="no">options</var><code translate="no" dir="ltr">] </code></td>
<td><p>Adjust or disable the <a href="/about/versions/17/behavior-changes-all#app-memory-limits">memory limits imposed on devices running Android 17 and higher</a>. Has no effect on devices running Android 16 and lower.</p>
<p>Subcommands are:</p>
<ul>
<li><p><code translate="no" dir="ltr">ignore </code><var translate="no">uid</var><code translate="no" dir="ltr">|none|all</code>: Instructs the memory limiter to ignore some or all processes. Passing a UID (Android User ID) instructs the memory limiter to ignore enforcement on all processes associated with that UID. You can also pass <code translate="no" dir="ltr">all</code> (ignore all apps) or <code translate="no" dir="ltr">none</code> (do not ignore any apps). Passing <code translate="no" dir="ltr">none</code> overrides any previous calls to <code translate="no" dir="ltr">am memory-limiter ignore</code>.</p>
<p>If you instruct the memory limiter to ignore a UID, you can still apply a manual memory limit to a process within the app by calling <code translate="no" dir="ltr">am memory-limiter manual</code>.</p></li>
<li><code translate="no" dir="ltr">manual </code><var translate="no">pid</var><code translate="no" dir="ltr"> </code><var translate="no">limit</var><code translate="no" dir="ltr">|max|none</code>: Instructs the system to impose a memory constraint on the process with the specified PID (Process ID). The memory constraint is specified as an integer number of MB; for example, passing 30 specifies that the process is limited to 30 MB of memory. Passing <code translate="no" dir="ltr">max</code> removes all memory limits on that process. Passing <code translate="no" dir="ltr">none</code> removes any manual limits set on the process, restoring the system's default limit (if any).</li>
<li><code translate="no" dir="ltr">status</code>: Reports the current status of the memory limiter. The status includes the memory limits imposed on visible and non-visible processes.</li>
</ul></td>
</tr>
</tbody>
</table>

#### Specification for intent arguments

For activity manager commands that take an `intent` argument, you can specify the intent with the following options:

Show all

`-a ``action`
Specify the intent action, such as `android.intent.action.VIEW`. You can declare this only once.

`-d ``data_uri`
Specify the intent data URI, such as `content://contacts/people/1`. You can declare this only once.

`-t ``mime_type`
Specify the intent MIME type, such as `image/png`. You can declare this only once.

`-c ``category`
Specify an intent category, such as `android.intent.category.APP_CONTACTS`.

`-n ``component`
Specify the component name with package name prefix to create an explicit intent, such as `com.example.app/.ExampleActivity`.

`-f ``flags`
Add flags to the intent, as supported by [`setFlags()`](/reference/android/content/Intent#setFlags(int)).

`--esn ``extra_key`
Add a null extra. This option is not supported for URI intents.

`-e | --es ``extra_key`` ``extra_string_value`
Add string data as a key-value pair.

`--ez ``extra_key`` ``extra_boolean_value`
Add boolean data as a key-value pair.

`--ei ``extra_key`` ``extra_int_value`
Add integer data as a key-value pair.

`--el ``extra_key`` ``extra_long_value`
Add long data as a key-value pair.

`--ef ``extra_key`` ``extra_float_value`
Add float data as a key-value pair.

`--eu ``extra_key`` ``extra_uri_value`
Add URI data as a key-value pair.

`--ecn ``extra_key`` ``extra_component_name_value`
Add a component name, which is converted and passed as a [`ComponentName`](/reference/android/content/ComponentName) object.

`--eia ``extra_key`` ``extra_int_value``[,``extra_int_value``...]`
Add an array of integers.

`--ela ``extra_key`` ``extra_long_value``[,``extra_long_value``...]`
Add an array of longs.

`--efa ``extra_key`` ``extra_float_value``[,``extra_float_value``...]`
Add an array of floats.

`--grant-read-uri-permission`
Include the flag [`FLAG_GRANT_READ_URI_PERMISSION`](/reference/android/content/Intent#FLAG_GRANT_READ_URI_PERMISSION).

`--grant-write-uri-permission`
Include the flag [`FLAG_GRANT_WRITE_URI_PERMISSION`](/reference/android/content/Intent#FLAG_GRANT_WRITE_URI_PERMISSION).

`--debug-log-resolution`
Include the flag [`FLAG_DEBUG_LOG_RESOLUTION`](/reference/android/content/Intent#FLAG_DEBUG_LOG_RESOLUTION).

`--exclude-stopped-packages`
Include the flag [`FLAG_EXCLUDE_STOPPED_PACKAGES`](/reference/android/content/Intent#FLAG_EXCLUDE_STOPPED_PACKAGES).

`--include-stopped-packages`
Include the flag [`FLAG_INCLUDE_STOPPED_PACKAGES`](/reference/android/content/Intent#FLAG_INCLUDE_STOPPED_PACKAGES).

`--activity-brought-to-front`
Include the flag [`FLAG_ACTIVITY_BROUGHT_TO_FRONT`](/reference/android/content/Intent#FLAG_ACTIVITY_BROUGHT_TO_FRONT).

`--activity-clear-top`
Include the flag [`FLAG_ACTIVITY_CLEAR_TOP`](/reference/android/content/Intent#FLAG_ACTIVITY_CLEAR_TOP).

`--activity-clear-when-task-reset`
Include the flag [`FLAG_ACTIVITY_CLEAR_WHEN_TASK_RESET`](/reference/android/content/Intent#FLAG_ACTIVITY_CLEAR_WHEN_TASK_RESET).

`--activity-exclude-from-recents`
Include the flag [`FLAG_ACTIVITY_EXCLUDE_FROM_RECENTS`](/reference/android/content/Intent#FLAG_ACTIVITY_EXCLUDE_FROM_RECENTS).

`--activity-launched-from-history`
Include the flag [`FLAG_ACTIVITY_LAUNCHED_FROM_HISTORY`](/reference/android/content/Intent#FLAG_ACTIVITY_LAUNCHED_FROM_HISTORY).

`--activity-multiple-task`
Include the flag [`FLAG_ACTIVITY_MULTIPLE_TASK`](/reference/android/content/Intent#FLAG_ACTIVITY_MULTIPLE_TASK).

`--activity-no-animation`
Include the flag [`FLAG_ACTIVITY_NO_ANIMATION`](/reference/android/content/Intent#FLAG_ACTIVITY_NO_ANIMATION).

`--activity-no-history`
Include the flag [`FLAG_ACTIVITY_NO_HISTORY`](/reference/android/content/Intent#FLAG_ACTIVITY_NO_HISTORY).

`--activity-no-user-action`
Include the flag [`FLAG_ACTIVITY_NO_USER_ACTION`](/reference/android/content/Intent#FLAG_ACTIVITY_NO_USER_ACTION).

`--activity-previous-is-top`
Include the flag [`FLAG_ACTIVITY_PREVIOUS_IS_TOP`](/reference/android/content/Intent#FLAG_ACTIVITY_PREVIOUS_IS_TOP).

`--activity-reorder-to-front`
Include the flag [`FLAG_ACTIVITY_REORDER_TO_FRONT`](/reference/android/content/Intent#FLAG_ACTIVITY_REORDER_TO_FRONT).

`--activity-reset-task-if-needed`
Include the flag [`FLAG_ACTIVITY_RESET_TASK_IF_NEEDED`](/reference/android/content/Intent#FLAG_ACTIVITY_RESET_TASK_IF_NEEDED).

`--activity-single-top`
Include the flag [`FLAG_ACTIVITY_SINGLE_TOP`](/reference/android/content/Intent#FLAG_ACTIVITY_SINGLE_TOP).

`--activity-clear-task`
Include the flag [`FLAG_ACTIVITY_CLEAR_TASK`](/reference/android/content/Intent#FLAG_ACTIVITY_CLEAR_TASK).

`--activity-task-on-home`
Include the flag [`FLAG_ACTIVITY_TASK_ON_HOME`](/reference/android/content/Intent#FLAG_ACTIVITY_TASK_ON_HOME).

`--receiver-registered-only`
Include the flag [`FLAG_RECEIVER_REGISTERED_ONLY`](/reference/android/content/Intent#FLAG_RECEIVER_REGISTERED_ONLY).

`--receiver-replace-pending`
Include the flag [`FLAG_RECEIVER_REPLACE_PENDING`](/reference/android/content/Intent#FLAG_RECEIVER_REPLACE_PENDING).

`--selector`
Requires the use of `-d` and `-t` options to set the intent data and type.

`URI`` ``component`` ``package`
You can directly specify a URI, package name, and component name when not qualified by one of the preceding options. When an argument is unqualified, the tool assumes the argument is a URI if it contains a ":" (colon). The tools assumes the argument is a component name if it contains a "/" (forward-slash); otherwise it assumes the argument is a package name.

### Call package manager (`pm`)

Within an `adb` shell, you can issue commands with the package manager (`pm`) tool to perform actions and queries on app packages installed on the device.

While in a shell, the `pm` syntax is:

``` none
pm command
```

You can also issue a package manager command directly from `adb` without entering a remote shell. For example:

``` none
adb shell pm uninstall com.example.MyApp
```

**Table 2.** Available package manager commands

<table>
<colgroup>
<col style="width: 50%" />
<col style="width: 50%" />
</colgroup>
<thead>
<tr class="header">
<th>Command</th>
<th>Description</th>
</tr>
</thead>
<tbody>
<tr class="odd">
<td><code translate="no" dir="ltr"> list packages [</code><var translate="no">options</var><code translate="no" dir="ltr">] </code><var translate="no">filter</var><code translate="no" dir="ltr"> </code></td>
<td>Print all packages, optionally only those whose package name contains the text in <var translate="no">filter</var>.
<p>Options:</p>
<ul>
<li><code translate="no" dir="ltr">-f</code>: See associated file.</li>
<li><code translate="no" dir="ltr">-d</code>: Filter to only show disabled packages.</li>
<li><code translate="no" dir="ltr">-e</code>: Filter to only show enabled packages.</li>
<li><code translate="no" dir="ltr">-s</code>: Filter to only show system packages.</li>
<li><code translate="no" dir="ltr">-3</code>: Filter to only show third-party packages.</li>
<li><code translate="no" dir="ltr">-i</code>: See the installer for the packages.</li>
<li><code translate="no" dir="ltr">-u</code>: Include uninstalled packages.</li>
<li><code translate="no" dir="ltr">--user </code><var translate="no">user_id</var>: The user space to query.</li>
</ul></td>
</tr>
<tr class="even">
<td><code translate="no" dir="ltr"> list permission-groups </code></td>
<td>Print all known permission groups.</td>
</tr>
<tr class="odd">
<td><code translate="no" dir="ltr"> list permissions [</code><var translate="no">options</var><code translate="no" dir="ltr">] </code><var translate="no">group</var><code translate="no" dir="ltr"> </code></td>
<td>Print all known permissions, optionally only those in <var translate="no">group</var>.
<p>Options:</p>
<ul>
<li><code translate="no" dir="ltr">-g</code>: Organize by group.</li>
<li><code translate="no" dir="ltr">-f</code>: Print all information.</li>
<li><code translate="no" dir="ltr">-s</code>: Short summary.</li>
<li><code translate="no" dir="ltr">-d</code>: Only list dangerous permissions.</li>
<li><code translate="no" dir="ltr">-u</code>: List only the permissions users will see.</li>
</ul></td>
</tr>
<tr class="even">
<td><code translate="no" dir="ltr"> list instrumentation [</code><var translate="no">options</var><code translate="no" dir="ltr">] </code></td>
<td>List all test packages.
<p>Options:</p>
<ul>
<li><code translate="no" dir="ltr">-f</code>: List the APK file for the test package.</li>
<li><var translate="no">target_package</var>: List test packages for only this app.</li>
</ul></td>
</tr>
<tr class="odd">
<td><code translate="no" dir="ltr"> list features </code></td>
<td>Print all features of the system.</td>
</tr>
<tr class="even">
<td><code translate="no" dir="ltr"> list libraries </code></td>
<td>Print all the libraries supported by the current device.</td>
</tr>
<tr class="odd">
<td><code translate="no" dir="ltr"> list users </code></td>
<td>Print all users on the system.</td>
</tr>
<tr class="even">
<td><code translate="no" dir="ltr"> path </code><var translate="no">package</var><code translate="no" dir="ltr"> </code></td>
<td>Print the path to the APK of the given <var translate="no">package</var>.</td>
</tr>
<tr id="-t-option" class="odd">
<td><code translate="no" dir="ltr"> install [</code><var translate="no">options</var><code translate="no" dir="ltr">] </code><var translate="no">path</var><code translate="no" dir="ltr"> </code></td>
<td>Install a package, specified by <var translate="no">path</var>, to the system.
<p>Options:</p>
<ul>
<li><code translate="no" dir="ltr">-r</code>: Reinstall an existing app, keeping its data.</li>
<li><code translate="no" dir="ltr">-t</code>: Allow test APKs to be installed. Gradle generates a test APK when you have only run or debugged your app or have used the Android Studio <strong>Build &gt; Build APK</strong> command. If the APK is built using a developer preview SDK, you must include the <a href="/studio/command-line/adb#-t-option"><code translate="no" dir="ltr">-t</code> option</a> with the <code translate="no" dir="ltr">install</code> command if you are installing a test APK.</li>
<li><code translate="no" dir="ltr">-i </code><var translate="no">installer_package_name</var>: Specify the installer package name.</li>
<li><code translate="no" dir="ltr">--user </code><var translate="no">user_id</var>: Specify the user to install the package for. By default, the package is installed for all users existing on the device.</li>
<li><code translate="no" dir="ltr">--install-location </code><var translate="no">location</var>: Set the install location using one of the following values:
<ul>
<li><code translate="no" dir="ltr">0</code>: Use the default install location.</li>
<li><code translate="no" dir="ltr">1</code>: Install on internal device storage.</li>
<li><code translate="no" dir="ltr">2</code>: Install on external media.</li>
</ul></li>
<li><code translate="no" dir="ltr">-f</code>: Install package on the internal system memory.</li>
<li><code translate="no" dir="ltr">-d</code>: Allow version code downgrade.</li>
<li><code translate="no" dir="ltr">-g</code>: Grant all permissions listed in the app manifest.</li>
<li><code translate="no" dir="ltr">--fastdeploy</code>: Quickly update an installed package by only updating the parts of the APK that changed.</li>
<li><p><span id="incremental"><code translate="no" dir="ltr">--incremental</code>: Installs enough of the APK to launch the app while streaming the remaining data in the background. To use this feature, you must sign the APK, create an <a href="/studio/command-line/apksigner#v4-signing-enabled">APK Signature Scheme v4 file</a>, and place this file in the same directory as the APK. This feature is only supported on certain devices. This option forces <code translate="no" dir="ltr">adb</code> to use the feature or fail if it is not supported, with verbose information on why it failed. Append the <code translate="no" dir="ltr">--wait</code> option to wait until the APK is fully installed before granting access to the APK.</span></p>
<p><code translate="no" dir="ltr">--no-incremental</code> prevents <code translate="no" dir="ltr">adb</code> from using this feature.</p></li>
</ul></td>
</tr>
<tr class="even">
<td><code translate="no" dir="ltr"> uninstall [</code><var translate="no">options</var><code translate="no" dir="ltr">] </code><var translate="no">package</var><code translate="no" dir="ltr"> </code></td>
<td>Removes a package from the system.
<p>Options:</p>
<ul>
<li><code translate="no" dir="ltr">-k</code>: Keep the data and cache directories after package removal.</li>
<li><code translate="no" dir="ltr">--user </code><var translate="no">user_id</var>: Specifies the user for whom the package is removed. By default, the package is removed for all users on the device.</li>
<li><code translate="no" dir="ltr">--versionCode </code><var translate="no">version_code</var>: Only uninstalls if the app has the given version code.</li>
</ul></td>
</tr>
<tr class="odd">
<td><code translate="no" dir="ltr"> clear </code><var translate="no">package</var><code translate="no" dir="ltr"> </code></td>
<td>Delete all data associated with a package.</td>
</tr>
<tr class="even">
<td><code translate="no" dir="ltr"> enable </code><var translate="no">package_or_component</var><code translate="no" dir="ltr"> </code></td>
<td>Enable the given package or component (written as "package/class").</td>
</tr>
<tr class="odd">
<td><code translate="no" dir="ltr"> disable </code><var translate="no">package_or_component</var><code translate="no" dir="ltr"> </code></td>
<td>Disable the given package or component (written as "package/class").</td>
</tr>
<tr class="even">
<td style="white-space: nowrap"><code translate="no" dir="ltr"> disable-user [</code><var translate="no">options</var><code translate="no" dir="ltr">] </code><var translate="no">package_or_component</var><code translate="no" dir="ltr"> </code></td>
<td><p>Options:</p>
<ul>
<li><code translate="no" dir="ltr">--user </code><var translate="no">user_id</var>: The user to disable.</li>
</ul></td>
</tr>
<tr class="odd">
<td><code translate="no" dir="ltr"> grant </code><var translate="no">package_name</var><code translate="no" dir="ltr"> </code><var translate="no">permission</var><code translate="no" dir="ltr"> </code></td>
<td>Grant a permission to an app. On devices running Android 6.0 (API level 23) and higher, the permission can be any permission declared in the app manifest. On devices running Android 5.1 (API level 22) and lower, must be an optional permission defined by the app.</td>
</tr>
<tr class="even">
<td><code translate="no" dir="ltr"> revoke </code><var translate="no">package_name</var><code translate="no" dir="ltr"> </code><var translate="no">permission</var><code translate="no" dir="ltr"> </code></td>
<td>Revoke a permission from an app. On devices running Android 6.0 (API level 23) and higher, the permission can be any permission declared in the app manifest. On devices running Android 5.1 (API level 22) and lower, must be an optional permission defined by the app.</td>
</tr>
<tr class="odd">
<td><code translate="no" dir="ltr"> set-install-location </code><var translate="no">location</var><code translate="no" dir="ltr"> </code></td>
<td>Change the default install location. Location values:
<ul>
<li><code translate="no" dir="ltr">0</code>: Auto: Let system decide the best location.</li>
<li><code translate="no" dir="ltr">1</code>: Internal: Install on internal device storage.</li>
<li><code translate="no" dir="ltr">2</code>: External: Install on external media.</li>
</ul>
<p><strong>Note:</strong> This is only intended for debugging. Using this can cause apps to break and other undesirable behavior.</p></td>
</tr>
<tr class="even">
<td><code translate="no" dir="ltr"> get-install-location </code></td>
<td>Returns the current install location. Return values:
<ul>
<li><code translate="no" dir="ltr">0 [auto]</code>: Let system decide the best location</li>
<li><code translate="no" dir="ltr">1 [internal]</code>: Install on internal device storage</li>
<li><code translate="no" dir="ltr">2 [external]</code>: Install on external media</li>
</ul></td>
</tr>
<tr class="odd">
<td><code translate="no" dir="ltr"> set-permission-enforced </code><var translate="no">permission</var><code translate="no" dir="ltr"> [true | false] </code></td>
<td>Specify whether the given permission should be enforced.</td>
</tr>
<tr class="even">
<td><code translate="no" dir="ltr"> trim-caches </code><var translate="no">desired_free_space</var><code translate="no" dir="ltr"> </code></td>
<td>Trim cache files to reach the given free space.</td>
</tr>
<tr class="odd">
<td><code translate="no" dir="ltr"> create-user </code><var translate="no">user_name</var><code translate="no" dir="ltr"> </code></td>
<td>Create a new user with the given <var translate="no">user_name</var>, printing the new user identifier of the user.</td>
</tr>
<tr class="even">
<td><code translate="no" dir="ltr"> remove-user </code><var translate="no">user_id</var><code translate="no" dir="ltr"> </code></td>
<td>Remove the user with the given <var translate="no">user_id</var>, deleting all data associated with that user</td>
</tr>
<tr class="odd">
<td><code translate="no" dir="ltr"> get-max-users </code></td>
<td>Print the maximum number of users supported by the device.</td>
</tr>
<tr class="even">
<td><code translate="no" dir="ltr"> get-app-links [</code><var translate="no">options</var><code translate="no" dir="ltr">] [</code><var translate="no">package</var><code translate="no" dir="ltr">] </code></td>
<td><p>Print the domain verification state for the given <var translate="no">package</var>, or for all packages if none is specified. State codes are defined as follows:</p>
<ul>
<li><code translate="no" dir="ltr">none</code>: nothing has been recorded for this domain</li>
<li><code translate="no" dir="ltr">verified</code>: the domain has been successfully verified</li>
<li><code translate="no" dir="ltr">approved</code>: force-approved, usually through shell</li>
<li><code translate="no" dir="ltr">denied</code>: force-denied, usually through shell</li>
<li><code translate="no" dir="ltr">migrated</code>: preserved verification from a legacy response</li>
<li><code translate="no" dir="ltr">restored</code>: preserved verification from a user data restore</li>
<li><code translate="no" dir="ltr">legacy_failure</code>: rejected by a legacy verifier, unknown reason</li>
<li><code translate="no" dir="ltr">system_configured</code>: automatically approved by the device config</li>
<li><code translate="no" dir="ltr"> &gt;= 1024</code>: custom error code, which is specific to the device verifier</li>
</ul>
<p>Options are:</p>
<ul>
<li><code translate="no" dir="ltr">--user </code><var translate="no">user_id</var>: include user selections. Include all domains, not just autoVerify ones.</li>
</ul></td>
</tr>
<tr class="odd">
<td><code translate="no" dir="ltr"> reset-app-links [</code><var translate="no">options</var><code translate="no" dir="ltr">] [</code><var translate="no">package</var><code translate="no" dir="ltr">] </code></td>
<td><p>Reset domain verification state for the given package, or for all packages if none is specified.</p>
<ul>
<li><var translate="no">package</var>: the package to reset, or "all" to reset all packages</li>
</ul>
<p>Options are:</p>
<ul>
<li><code translate="no" dir="ltr">--user </code><var translate="no">user_id</var>: include user selections. Include all domains, not just autoVerify ones.</li>
</ul></td>
</tr>
<tr class="even">
<td><code translate="no" dir="ltr"> verify-app-links [</code><var translate="no">--re-verify</var><code translate="no" dir="ltr">] [</code><var translate="no">package</var><code translate="no" dir="ltr">] </code></td>
<td><p>Broadcast a verification request for the given <var translate="no">package</var>, or for all packages if none is specified. Only sends if the package has previously not recorded a response.</p>
<ul>
<li><code translate="no" dir="ltr">--re-verify</code>: send even if the package has recorded a response</li>
</ul></td>
</tr>
<tr class="odd">
<td><code translate="no" dir="ltr"> set-app-links [--package </code><var translate="no">package</var><code translate="no" dir="ltr">] </code><var translate="no">state</var><code translate="no" dir="ltr"> </code><var translate="no">domains</var><code translate="no" dir="ltr"> </code></td>
<td><p>Manually set the state of a domain for a package. The domain must be declared by the package as autoVerify for this to work. This command will not report a failure for domains that could not be applied.</p>
<ul>
<li><code translate="no" dir="ltr">--package </code><var translate="no">package</var>: the package to set, or "all" to set all packages</li>
<li><var translate="no">state</var>: the code to set the domains to. Valid values are:
<ul>
<li><code translate="no" dir="ltr">STATE_NO_RESPONSE (0)</code>: reset as if no response was ever recorded.</li>
<li><code translate="no" dir="ltr">STATE_SUCCESS (1)</code>: treat domain as successfully verified by domain verification agent. Note that the domain verification agent can override this.</li>
<li><code translate="no" dir="ltr">STATE_APPROVED (2)</code>: treat domain as always approved, preventing the domain verification agent from changing it.</li>
<li><code translate="no" dir="ltr">STATE_DENIED (3)</code>: treat domain as always denied, preventing the domain verification agent from changing it.</li>
</ul></li>
<li><var translate="no">domains</var>: space-separated list of domains to change, or "all" to change every domain.</li>
</ul></td>
</tr>
<tr class="even">
<td><code translate="no" dir="ltr"> set-app-links-user-selection --user </code><var translate="no">user_id</var><code translate="no" dir="ltr"> [--package </code><var translate="no">package</var><code translate="no" dir="ltr">] </code><var translate="no">enabled</var><code translate="no" dir="ltr"> </code><var translate="no">domains</var><code translate="no" dir="ltr"> </code></td>
<td><p>Manually set the state of a host user selection for a package. The domain must be declared by the package for this to work. This command will not report a failure for domains that could not be applied.</p>
<ul>
<li><code translate="no" dir="ltr">--user </code><var translate="no">user_id</var>: the user to change selections for</li>
<li><code translate="no" dir="ltr">--package </code><var translate="no">package</var>: the package to set</li>
<li><var translate="no">enabled</var>: whether to approve the domain</li>
<li><var translate="no">domains</var>: space-separated list of domains to change, or "all" to change every domain</li>
</ul></td>
</tr>
<tr class="odd">
<td><code translate="no" dir="ltr"> set-app-links-allowed --user </code><var translate="no">user_id</var><code translate="no" dir="ltr"> [--package </code><var translate="no">package</var><code translate="no" dir="ltr">] </code><var translate="no">allowed</var><code translate="no" dir="ltr"> </code></td>
<td><p>Toggle the auto-verified link-handling setting for a package.</p>
<ul>
<li><code translate="no" dir="ltr">--user </code><var translate="no">user_id</var>: the user to change selections for</li>
<li><code translate="no" dir="ltr">--package </code><var translate="no">package</var>: the package to set, or "all" to set all packages; packages will be reset if no package is specified</li>
<li><var translate="no">allowed</var>: true to allow the package to open auto-verified links, false to disable</li>
</ul></td>
</tr>
<tr class="even">
<td><code translate="no" dir="ltr"> get-app-link-owners --user </code><var translate="no">user_id</var><code translate="no" dir="ltr"> [--package </code><var translate="no">package</var><code translate="no" dir="ltr">] </code><var translate="no">domains</var><code translate="no" dir="ltr"> </code></td>
<td><p>Print the owners for a specific domain for a given user in low- to high-priority order.</p>
<ul>
<li><code translate="no" dir="ltr">--user </code><var translate="no">user_id</var>: the user to query for</li>
<li><code translate="no" dir="ltr">--package </code><var translate="no">package</var>: optionally also print for all web domains declared by a package, or "all" to print all packages</li>
<li><var translate="no">domains</var>: space-separated list of domains to query for</li>
</ul></td>
</tr>
</tbody>
</table>

### Call device policy manager (`dpm`)

To help you develop and test your device management apps, issue commands to the device policy manager (`dpm`) tool. Use the tool to control the active admin app or change a policy's status data on the device.

While in a shell, the `dpm`syntax is:

``` none
dpm command
```

You can also issue a device policy manager command directly from `adb` without entering a remote shell:

``` none
adb shell dpm command
```

**Table 3.** Available device policy manager commands

<table>
<colgroup>
<col style="width: 50%" />
<col style="width: 50%" />
</colgroup>
<thead>
<tr class="header">
<th>Command</th>
<th>Description</th>
</tr>
</thead>
<tbody>
<tr class="odd">
<td style="white-space: nowrap"><code translate="no" dir="ltr">set-active-admin [</code><var translate="no">options</var><code translate="no" dir="ltr">] </code><var translate="no">component</var></td>
<td>Sets <var translate="no">component</var> as active admin.
<p>Options are:</p>
<ul>
<li><code translate="no" dir="ltr">--user </code><var translate="no">user_id</var>: Specify the target user. You can also pass <code translate="no" dir="ltr">--user current</code> to select the current user.</li>
</ul></td>
</tr>
<tr class="even">
<td style="white-space: nowrap"><code translate="no" dir="ltr">set-profile-owner [</code><var translate="no">options</var><code translate="no" dir="ltr">] </code><var translate="no">component</var></td>
<td>Set <var translate="no">component</var> as active admin and its package as profile owner for an existing user.
<p>Options are:</p>
<ul>
<li><code translate="no" dir="ltr">--user </code><var translate="no">user_id</var>: Specify the target user. You can also pass <code translate="no" dir="ltr">--user current</code> to select the current user.</li>
<li><code translate="no" dir="ltr">--name </code><var translate="no">name</var>: Specify the human-readable organization name.</li>
</ul></td>
</tr>
<tr class="odd">
<td style="white-space: nowrap"><code translate="no" dir="ltr">set-device-owner [</code><var translate="no">options</var><code translate="no" dir="ltr">] </code><var translate="no">component</var></td>
<td>Set <var translate="no">component</var> as active admin and its package as device owner.
<p>Options are:</p>
<ul>
<li><code translate="no" dir="ltr">--user </code><var translate="no">user_id</var>: Specify the target user. You can also pass <code translate="no" dir="ltr">--user current</code> to select the current user.</li>
<li><code translate="no" dir="ltr">--name </code><var translate="no">name</var>: Specify the human-readable organization name.</li>
</ul></td>
</tr>
<tr class="even">
<td style="white-space: nowrap"><code translate="no" dir="ltr">remove-active-admin [</code><var translate="no">options</var><code translate="no" dir="ltr">] </code><var translate="no">component</var></td>
<td>Disable an active admin. The app must declare <a href="/guide/topics/manifest/application-element#testOnly"><code translate="no" dir="ltr">android:testOnly</code></a> in the manifest. This command also removes device and profile owners.
<p>Options are:</p>
<ul>
<li><code translate="no" dir="ltr">--user </code><var translate="no">user_id</var>: Specify the target user. You can also pass <code translate="no" dir="ltr">--user current</code> to select the current user.</li>
</ul></td>
</tr>
<tr class="odd">
<td style="white-space: nowrap"><code translate="no" dir="ltr">clear-freeze-period-record</code></td>
<td>Clear the device's record of previously set freeze periods for system OTA updates. This is useful to avoid the device scheduling restrictions when developing apps that manage freeze periods. See <a href="/work/dpc/system-updates#development_and_testing">Manage system updates</a>.
<p>Supported on devices running Android 9.0 (API level 28) and higher.</p></td>
</tr>
<tr class="even">
<td style="white-space: nowrap"><code translate="no" dir="ltr">force-network-logs</code></td>
<td>Force the system to make any existing network logs ready for retrieval by a DPC. If there are connection or DNS logs available, the DPC receives the <a href="/reference/android/app/admin/DeviceAdminReceiver#onNetworkLogsAvailable(android.content.Context,%20android.content.Intent,%20long,%20int)"><code translate="no" dir="ltr">onNetworkLogsAvailable()</code></a> callback. See <a href="/work/dpc/logging#development_and_testing">Network activity logging</a>.
<p>This command is rate-limited. Supported on devices running Android 9.0 (API level 28) and higher.</p></td>
</tr>
<tr class="odd">
<td style="white-space: nowrap"><code translate="no" dir="ltr">force-security-logs</code></td>
<td>Force the system to make any existing security logs available to the DPC. If there are logs available, the DPC receives the <a href="/reference/android/app/admin/DeviceAdminReceiver#onSecurityLogsAvailable(android.content.Context,%20android.content.Intent)"><code translate="no" dir="ltr">onSecurityLogsAvailable()</code></a> callback. See <a href="/work/dpc/security#log_enterprise_device_activity">Log enterprise device activity</a>.
<p>This command is rate-limited. Supported on devices running Android 9.0 (API level 28) and higher.</p></td>
</tr>
</tbody>
</table>

### Take a screenshot

The `screencap` command is a shell utility for taking a screenshot of a device display.

While in a shell, the `screencap` syntax is:

``` none
screencap filename
```

To use `screencap` from the command line, enter the following:

``` none
adb shell screencap /sdcard/screen.png
```

Here's an example screenshot session, using the `adb` shell to capture the screenshot and the `pull` command to download the file from the device:

``` none
$ adb shell
shell@ $ screencap /sdcard/screen.png
shell@ $ exit
$ adb pull /sdcard/screen.png
```

Alternatively, if you omit the filename, `screencap` writes the image to standard output. When combined with the `-p` option to specify PNG format, you can stream the device screenshot directly to a file on your local machine.

Here's an example of capturing a screenshot and saving it locally in a single command:

``` none
# use 'exec-out' instead of 'shell' to get raw data
$ adb exec-out screencap -p > screen.png
```

### Record a video

The `screenrecord` command is a shell utility for recording the display of devices running Android 4.4 (API level 19) and higher. The utility records screen activity to an MPEG-4 file. You can use this file to create promotional or training videos or for debugging and testing.

In a shell, use the following syntax:

``` none
screenrecord [options] filename
```

To use `screenrecord` from the command line, enter the following:

``` none
adb shell screenrecord /sdcard/demo.mp4
```

Stop the screen recording by pressing Control+C. Otherwise, the recording stops automatically at three minutes or the time limit set by `--time-limit`.

To begin recording your device screen, run the `screenrecord` command to record the video. Then, run the `pull` command to download the video from the device to the host computer. Here's an example recording session:

``` none
$ adb shell
shell@ $ screenrecord --verbose /sdcard/demo.mp4
(press Control + C to stop)
shell@ $ exit
$ adb pull /sdcard/demo.mp4
```

The `screenrecord` utility can record at any supported resolution and bit rate you request, while retaining the aspect ratio of the device display. The utility records at the native display resolution and orientation by default, with a maximum length of three minutes.

Limitations of the `screenrecord` utility:

- Audio is not recorded with the video file.
- Video recording is not available for devices running Wear OS.
- Some devices might not be able to record at their native display resolution. If you encounter problems with screen recording, try using a lower screen resolution.
- Rotation of the screen during recording is not supported. If the screen does rotate during recording, some of the screen is cut off in the recording.

**Table 4.** `screenrecord` options

<table>
<colgroup>
<col style="width: 50%" />
<col style="width: 50%" />
</colgroup>
<thead>
<tr class="header">
<th>Options</th>
<th>Description</th>
</tr>
</thead>
<tbody>
<tr class="odd">
<td><code translate="no" dir="ltr">--help</code></td>
<td>Display command syntax and options</td>
</tr>
<tr class="even">
<td style="white-space: nowrap"><code translate="no" dir="ltr">--size </code><var translate="no">width</var><code translate="no" dir="ltr">x</code><var translate="no">height</var></td>
<td>Set the video size: <code translate="no" dir="ltr">1280x720</code>. The default value is the device's native display resolution (if supported), 1280x720 if not. For best results, use a size supported by your device's Advanced Video Coding (AVC) encoder.</td>
</tr>
<tr class="odd">
<td><code translate="no" dir="ltr">--bit-rate </code><var translate="no">rate</var></td>
<td>Set the video bit rate for the video, in megabits per second. The default value is 20Mbps. You can increase the bit rate to improve video quality, but doing so results in larger movie files. The following example sets the recording bit rate to 6Mbps:
<pre class="none" translate="no" dir="ltr" data-is-upgraded=""><code>screenrecord --bit-rate 6000000 /sdcard/demo.mp4</code></pre></td>
</tr>
<tr class="even">
<td><code translate="no" dir="ltr">--time-limit </code><var translate="no">time</var></td>
<td>Set the maximum recording time, in seconds. The default and maximum value is 180 (3 minutes).</td>
</tr>
<tr class="odd">
<td><code translate="no" dir="ltr">--rotate</code></td>
<td>Rotate the output 90 degrees. This feature is experimental.</td>
</tr>
<tr class="even">
<td><code translate="no" dir="ltr">--verbose</code></td>
<td>Display log information on the command-line screen. If you do not set this option, the utility does not display any information while running.</td>
</tr>
</tbody>
</table>

### Read ART profiles for apps

Starting in Android 7.0 (API level 24), the Android Runtime (ART) collects execution profiles for installed apps, which are used to optimize app performance. Examine the collected profiles to understand which methods are executed frequently and which classes are used during app startup.

**Note:** It is only possible to retrieve the execution profile filename if you have root access to the file system, for example, on an emulator.

To produce a text form of the profile information, use the following command:

``` none
adb shell cmd package dump-profiles package
```

To retrieve the file produced, use:

``` none
adb pull /data/misc/profman/package.prof.txt
```

### Reset test devices

If you test your app across multiple test devices, it may be useful to reset your device between tests, for example, to remove user data and reset the test environment. You can perform a factory reset of a test device running Android 10 (API level 29) or higher using the `testharness` `adb` shell command, as shown:

``` none
adb shell cmd testharness enable
```

When restoring the device using `testharness`, the device automatically backs up the RSA key that allows debugging through the current workstation in a persistent location. That is, after the device is reset, the workstation can continue to debug and issue `adb` commands to the device without manually registering a new key.

Additionally, to help make it easier and more secure to keep testing your app, using the `testharness` to restore a device also changes the following device settings:

- The device sets up certain system settings so that initial device setup wizards do not appear. That is, the device enters a state from which you can quickly install, debug, and test your app.
- Settings:
  - Disables lock screen.
  - Disables emergency alerts.
  - Disables auto-sync for accounts.
  - Disables automatic system updates.
- Other:
  - Disables preinstalled security apps.

If your app needs to detect and adapt to the default settings of the `testharness` command, use the [`ActivityManager.isRunningInUserTestHarness()`](/reference/android/app/ActivityManager#isRunningInUserTestHarness()).

### sqlite

`sqlite3` starts the `sqlite` command-line program for examining SQLite databases. It includes commands such as `.dump` to print the contents of a table and `.schema` to print the `SQL CREATE` statement for an existing table. You can also execute SQLite commands from the command line, as shown:

``` none
$ adb -s emulator-5554 shell
$ sqlite3 /data/data/com.example.app/databases/rssitems.db
SQLite version 3.3.12
Enter ".help" for instructions
```

**Note:** It is only possible to access a SQLite database if you have root access to the file system, for example, on an emulator.

For more information, see the <a href="http://www.sqlite.org/cli.html" class="external-link"><code translate="no" dir="ltr">sqlite3</code> command line documentation</a>.

## adb USB backends

The adb server can interact with the USB stack through two backends. It can either use the native backend of the OS (Windows, Linux, or macOS) or it can use the `libusb` backend. Some features, such as `attach`, `detach`, and USB speed detection, are only available when using `libusb` backend.

You can choose a backend by using the `ADB_LIBUSB` environment variable. If it isn't set, adb uses its default backend. The default behavior varies among OS. Starting with [ADB v34](https://developer.android.com/tools/releases/platform-tools#revisions), the `libusb` backend is used by default on all OS except Windows, where the native backend is used by default. If `ADB_LIBUSB` is set, it determines whether the native backend or `libusb` is used. See the [adb manual page](https://android.googlesource.com/platform/packages/modules/adb/+/refs/heads/master/docs/user/adb.1.md) for more information about adb environment variables.

**Experimental:** Support for using the `libusb` backend with Windows is experimental. As of ADB v34, only the macOS and Linux platforms have been tested with the `libusb` library.

## adb mDNS backends

ADB uses the mDNS (multicast DNS) protocol to automatically connect the server and devices for wireless debugging. As of ADB v37, The ADB server ships with two mDNS backends, `libadbmdns` and `openscreen`.

The default and recommended backend is `libadbmdns`. This behavior can be changed using the environment variable `ADB_MDNS_OPENSCREEN` (set to `1` or `0`). Support for the Openscreen backend on macOS starts at ADB v35. Windows and Linux are supported as of ADB v34.

## adb Burst Mode (starting with ADB 36.0.0)

Burst Mode is an experimental feature that lets ADB keep sending packets to a device even before the device has responded to the previous packet. This greatly increases the throughput of ADB when transferring large files and also reduces latency while debugging.

Burst Mode is disabled by default. To enable the feature, do one of the following:

- Set the environment variable `ADB_BURST_MODE` to `1`.
- In Android Studio, go to the debugger settings at **File** (or **Android Studio** on macOS) **\> Settings \> Build, Execution, Deployment \> Debugger** and set **ADB Server Burst Mode** to **Enabled**.
