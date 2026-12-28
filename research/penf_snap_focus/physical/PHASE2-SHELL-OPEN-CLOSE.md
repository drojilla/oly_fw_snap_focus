# Phase 2 · Open and close the stock shell without commands

**Owner review only. No session has been tested or authorized here.**
On 2026-12-23 the owner put this check **before phases 0 and 1**, with the
Panasonic Lumix G 14 mm f/2.5 II (H-H014A) mounted on the stock Olympus
PEN-F E122 3.1 build 3101. The question is whether one identified,
isolated session opens and closes cleanly. End the session here even
if the prompt looks familiar.

Read the [approval and stop rules](TEST-PLAN.md#approval-for-later-phases)
and the [recovery limits](../../../docs/boot/pen-f/RECOVERY.md). Require
explicit owner approval **at the time of each action**, including card
preparation, setting changes, connection and any repeat. Review the
client, isolation, expected security, identification method and exit plan
before starting. Agree on the stop actions in advance. Missing safeguards
block the check. Use a private copy of the [session log](SESSION-LOG-TEMPLATE.md).

## A · Establish ordinary operation

- [ ] Back up all photos and videos to the computer. Set aside the photo
      card. Use an empty, dedicated SD card formatted in the camera.
      Check which card is selected before any format.
- [ ] Change lenses only with power off. Confirm stock installation history
      against the [identity requirements](TEST-PLAN.md#evidence-boundary).
      Photograph each settings screen privately for manual restoration.
      Check the displayed versions against the owner's expected body 3.1
      and lens 1.1. A version display alone cannot identify build 3101.
- [ ] Fully charge the battery. Have a charged spare if available. Without
      the test card, verify and log normal startup, a shot and shutdown.
- [ ] Use an isolated location away from other users and public networks.
      Disable phone tethering. Compare the networks visible on the computer
      before and during the trial without recording identifiers.
- [ ] Recheck Private Wi-Fi mode. The owner reported confirming Private and
      changing the private password with the movie button on 2026-12-23.
      Renew it privately if time has elapsed or it may have been exposed.
      Keep credentials, network identifiers, addresses and screen images
      out of the log.

## B · Review the dedicated card on the computer

- [ ] At the card root, create `PARAMDT`. Its only parameter file must be
      `CP000001.CSV`, a plain text file containing this single line.

```text
Wifi shell,0xF971,1,1
```

- [ ] Verify the path, contents and absence of other test files. Keep
      the card inventory private. Eject safely.

The [stock study](../../../docs/protocols/pen-f/WIFI_DEBUG.md) shows a
RAM override in bounded execution. It does not guarantee that all state
will be restored. Do not add any other parameters, use USB, request
motion or perform storage operations through the shell.

## C · Observe one opening

1. [ ] With the camera off, insert the dedicated card and switch on.
       Record elapsed time, display changes and warnings. Apply section E
       immediately on any anomaly.
2. [ ] Look for a single new network. Record only the count, whether it
       matches the expected camera and whether it requests a password.
       Static analysis at `0x60aaa71c` shows use of stored Wi-Fi settings.
       An open network was reported on an E-M5 III. PEN-F security is
       unknown. Stop on unexpected security or uncertain identity.
3. [ ] If no network appears and everything else is normal, the owner's
       proposal allows **one** separately reviewed and approved retry.
       Switch off fully, remove the battery for 10 seconds, refit and
       restart under a new session ID. This is based on another body.
       Without that approval, or if still absent, go to D. No further tries.
4. [ ] Only for the verified, isolated network, join from the approved
       computer. Record whether it received an address. Require an
       independently identified camera endpoint and a reviewed passive
       client. Never guess an address or probe for a service.
5. [ ] Require **zero client application bytes on connect and throughout
       the observation**. Review a raw TCP client such as `nc <host> 23`
       with no input. BSD telnet and PuTTY in Telnet mode can send IAC
       option negotiation automatically. Stock handling of IAC is unknown.
       Exclude clients with automatic negotiation. If in doubt, verify
       zero outgoing payload in a capture against a local test fixture
       before approval; [verify_silent_client.py](verify_silent_client.py)
       runs that loopback check without a camera. Stop if that cannot be
       established.
       Open the approved TCP port 23 connection and record any greeting
       or prompt. **Send nothing, including Enter or `help`.**
       No challenge was found in the inspected command path. Assume
       anyone on the network could issue commands. Actual PEN-F behavior
       is unknown.
6. [ ] Close locally, for example by closing the client window. Disconnect
       the computer from the network and proceed directly to D.

## D · Close and verify twice

1. [ ] Close any client locally and disconnect. Switch the camera off
       normally and wait for shutdown. Never pull the battery while on.
       Clearing F971 or deleting the file cannot stop a running listener.
2. [ ] Remove the test card only when fully off. If shutdown fails, keep
       the setup isolated, stop and seek help.
3. [ ] Start without the test card. Check normal startup without warnings,
       disappearance of the camera network, ordinary shutter operation,
       settings against the private references and both firmware displays.
       If any check fails, stop and seek help. Do not retry blindly.
4. [ ] After a clean check, switch off and repeat all five checks on a
       second start. Log each start separately, including duration.
5. [ ] With the card removed, delete only the test file on the computer
       and verify its absence before any reinsertion. After clean closure
       and approval, reformat the dedicated card in the camera. Preserve
       any later phase's private observations before reformatting.

## E · Stop immediately

Stop on a warning, unexpected screen or access, restart, unresponsive
body, extra network, unexpected connection request, output beyond the
reviewed greeting or prompt, hang, loss of isolation or any doubt.
Send nothing. Isolate, close locally and follow D when safe. If ordinary
startup fails, do not attempt USB update mode or improvise recovery.
Record the failure and seek service.

Record the time, display, connection outcome, safe verbatim greeting,
duration, anomalies and both checks. A missing prompt or unverified exit
leaves phase 2 open. Even a clean result grants no query permission.
[Phase 3](PHASE3-AT-REST-QUERIES.md) requires its own new session.
