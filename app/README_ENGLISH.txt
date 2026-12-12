MJS Studio v7.22 - Owner: Muhammad Javaid Soomro (mjsoomro11@gmail.com)
Ready to use - no setup needed. Nothing to insert, nothing to configure.

FOR BUYERS (3 steps)
1. Unzip the folder.
2. Mac: double-click start.command. Windows: double-click Start_Windows.bat.
   The first run prepares everything by itself (a few minutes, one time).
   Your browser opens the studio automatically.
3. Log in with the Gmail and password the admin gave you.
Keep the small black window open while you work; close it to stop the studio.
The bottom of the left menu shows how much access time you have left.

HOW TO MAKE A VIDEO
Step 1: Give voice - upload a voice file, or use Text to Audio:
        type text, pick from many voices in 38 languages, press
        Generate Voice, then "Make Video From This Voice".
Step 2: Pick a template from the demo pictures (96 styles).
        Hover a template card to watch its demo video, or press
        "Watch demo". The dashboard also plays a demo video made
        with MJS Studio.
Step 3: Captions ON or OFF, and pick a style.
Step 4: Size 9:16 vertical, 16:9 wide, or 1:1 square.
Press the big Make Video button. When it is ready, the Editor opens:
play the video, click any scene in the bottom strip, change its picture,
effect, motion, transition or text, then press Apply & Re-make.
Press the big Export button at the top right of the Editor:
choose quality, press Export video, watch the % progress, then
press Download MP4. Title, description and prompt are optional
inside the same Export panel.

NEW IN v7.21 - LISTENING FIX
- Fixed "metadata_errors" error: listening library versions are now pinned
  (faster-whisper 1.2.1 + PyAV below 19) and the app also repairs the call
  itself. First run of v7.21 reinstalls components automatically.
- Errors now show a clear English message with Retry, never raw code errors.

NEW IN v7.21 - SPEED
- Listening is much faster: Fast model by default (Settings > Listening speed:
  Fast / Balanced / Best). Same audio again = instant from cache, no re-listening.
- Scenes make in parallel, pictures cached and shared between videos.
- Faster render presets + automatic hardware encode when available
  (Mac VideoToolbox / Windows NVENC-QSV), safe fallback built in.
- Progress shows real stage timings: scenes seconds and total made-in seconds.

NEW IN v7.21
- Export lives in the Editor: big Export button always visible at
  the top right. It opens the Export panel (quality, MP4 format,
  % progress, Download MP4, optional title/description/prompt).
- The separate Export page is removed. The left-menu Export item
  opens the Editor with the Export panel open.
- Scene Board OK lands in the Editor with the preview playing and
  VIDEO, CAPTIONS, VOICE and MUSIC tracks visible for editing.

NEW IN v7.21
- Video making shows % complete, stage and estimated time left in
  Audio to Video, Editor and Dashboard (Now Making card).
- Making runs in the background: open Templates or Dashboard, or
  reload - the video keeps making and progress reattaches.
- Dashboard Recent Videos: finished videos stay saved with poster,
  title, date and duration. Play or Download again anytime, even
  after restarting the studio.
- Contact card: WhatsApp +923081612468 and mjsoomro11@gmail.com
  (admin can change it in Settings).
- Scene Board: Make Video opens the board at once. Scenes appear
  in sequence (5 per row) with Waiting / Making / Done status and
  playing motion previews. Three-dots menu per scene: Remake,
  Change words, Replace with my media, Delete. When all scenes are
  done, press OK - Open Editor for settings and Export.
- Listening shows elapsed seconds and a Retry button if it stalls -
  never silent forever.
- Faster on older computers: template demos load only on hover
  (24 cards at a time, Show more for the rest), dashboard demo does
  not auto-play, demo videos compressed smaller.

NEW IN v7.21
- 96 styles with demo picture + demo video each, searchable,
  in 19 categories (Health, History, Kids, Business, Motivation,
  Storybook, Doodle, Anime, 3D, Photo, Art and more).
- Bulk Image Generator page: one prompt per line, aspect ratio
  (9:16 / 16:9 / 1:1), template style, Character Match and
  Style Match, Generate with Stop, per-image Download and
  Regenerate, Select All and Download ZIP of selected images.
- 1:1 Square size everywhere (video flow, Editor, Settings).
- Editor toolbar: Mirror, Crop, Trim Left, Trim Right, Add Media.
  Size & Position sliders (scale + move left/right/up/down) apply
  to the selected scene in the real render.
- Templates page search. Admin only: Add Template (name, category,
  style prompt, description, preview picture), Edit Template and
  Delete Template - buyers see the updated list at once.
- Create flow Advanced: Character consistency, Style match and
  Clip duration per scene (Auto or 3-10 seconds).
- Dashboard contact card (WhatsApp/email) - admin edits it in
  Settings; every buyer sees it.

EARLIER (v7.21)
- Dark and Light theme (top bar button or Settings), 5 accent colours.
- Settings: click sound + volume, default language/template/size/
  quality/captions/music volume, auto-save project, clear cache.
- Caption templates gallery with preview pictures (Captions page,
  video flow and Editor). Captions are made from your voice.
- Auto sound effects ON by default (whoosh + soft pop), with volume
  control; upload your own music / sound effect files too.
- Editor: Add Media (your own image/video as a scene), replace a
  scene, and your own logo/sticker overlay.
- Voice Generator (Text to Audio), Video Generator (Audio to
  Video) and Video Editor (Editing) are labelled clearly.

GOOD TO KNOW
- Natural templates use real free video and photos. Styled templates
  (cartoon, anime, painting...) make a picture in that exact style.
- At busy times the free picture service can be slow. The video still
  completes; it may just take longer.
- The studio runs on your own computer at http://127.0.0.1:8790
  (port 8790, so it never clashes with other MJS tools).

SECURITY
- Passwords must be at least 8 characters with a letter and a number.
- Buyers can change their own password in Settings (Account &
  Security). The admin can change the admin password in Settings and
  on the Admin page. Changing a password logs out every session.
- 5 wrong login attempts lock that account for 5 minutes.
- Changing a buyer password or plan, disabling, removing, or expiry
  logs that buyer out at once. Passwords are never shown anywhere.

FOR THE ADMIN (owner login only - admin email is not shown to buyers)
Contact shown to buyers: mjsoomro11@gmail.com, WhatsApp +923081612468
- First run: set your admin password. That becomes your password.
- Only you see the Admin menu. Buyers never see it.
- Admin page: add a buyer Gmail + password, choose their plan
  (Audio Only / Video Only / Full Studio) and 2 days / 1 week /
  1 month / custom days, extend access, reset a buyer password,
  change plan, disable/enable, or remove a buyer. Expired or
  disabled buyers cannot log in.
- Admin page also has "Replace demo video": upload your own MP4 and
  it becomes the dashboard demo for you and every buyer.
- UPDATING: replace the folder with the new version, but copy your old
  users.json (and the work folder) into the new folder first - that
  keeps your admin password and all buyers. Without users.json you
  will set the admin password again and buyers must be added again.

MAC "DAMAGED" MESSAGE (only if it appears)
It is not real damage; it happens when the file came through WhatsApp
or a browser. Click Cancel (never Move to Bin), open Terminal, and run:
  xattr -dr com.apple.quarantine ~/Downloads/MJS-Studio
(adjust the path if the folder is somewhere else), then double-click
start.command again.

NEW IN v7.21
- Editor rebuilt like a desktop editor: toolbar on top (project name,
  Undo/Redo, 9:16 / 16:9, quality, Apply & Re-make, Export), tool rail
  on the left (Media, Templates, Captions, Text, Effects, Transitions,
  Music, Sound, Stickers, Settings), the video playing in the centre,
  scene properties on the right, and a full timeline below with VIDEO,
  CAPTIONS, VOICE and MUSIC tracks, a playhead, and timeline zoom.
  Clips attach in sequence; click a clip to edit it, drag to reorder,
  drag its right edge to trim. Undo/Redo works for scene edits.
- Colour contrast refined across the whole app: deep charcoal surfaces,
  clear white text, readable secondary text, one accent colour used for
  buttons and active states. Dark and Light themes both refined.

NEW IN v7.21
- Voice Clone inside Text to Audio: add or record a 10-30 second voice
  sample, write text, Generate in Cloned Voice, Download MP3, or press
  Use in Video to send it straight into Audio to Video. First use asks
  for a one-time in-app download (about 90 MB); nothing to install by
  hand and no website opens. Works on Windows and modern Macs; very old
  Intel Macs on macOS older than 13 show a clear message instead.
  Only clone your own voice or a voice you have permission to use.
- Template demos are real motion videos (walking, sitting, working,
  nature moving), not zooming pictures.
- Editor redesigned clean and sharp (HD, CapCut-style). Export box is
  inside the Editor: Download MP4, quality, and optional Title,
  Description and thumbnail Prompt with copy buttons.
- Audio to Video page is fully open: big Upload Your File area with
  detected audio info, template and caption template pickers, Media
  type (Only Pictures / Only Videos / Mix), picture/clip change
  seconds, Character Consistency with character description, size,
  captions, music and sound - all visible, nothing hidden.
- Auto-update: see ADMIN UPDATE STEPS below.

ADMIN UPDATE STEPS (Javaid)
1. Upload the new studio zip to your own link (Google Drive direct
   download link or GitHub release).
2. Make a small text file named version.json with exactly this shape:
   {"version":"7.5","url":"https://your-link/MJS_Studio.zip","notes":"What is new"}
   Upload it to a public link too (raw file link).
3. In the studio, Settings > Updates (Admin only): paste the
   version.json link into Update URL and Save.
4. Buyers then see "Update Available" automatically when they open the
   studio. One click downloads and installs the update. Their login
   (users.json), projects, settings and cloned voices are preserved.
   They press Restart Now to finish.
If no Update URL is set, or the buyer is offline, nothing shows and
no error appears.

NEW IN v7.21 - SIDEBAR + CONTRAST
- Recent Videos in left sidebar (near Export) with play + download again; dashboard Recent kept.
- Contact & Support card moved up in sidebar: WhatsApp +923081612468, mjsoomro11@gmail.com.
- Colourful professional MJS Studio logo/branding.
- Strong readable contrast in both Dark and Light modes.

NEW IN v7.21 - FASTEST + STUCK FIX
- A failed picture/video source no longer stops the whole video: the
  scene falls back (other source, then template picture/clip) and the
  video completes. Listening failure also falls back to even scenes.
- Time-left estimate fixed: no fake long estimate at low percent,
  no estimate on error - press Retry.
- Fast mode ON by default (720p fast preview); final export quality
  is chosen in the Editor Export panel.
- Faster: shorter source timeouts, no long free-service wait,
  parallel scenes, transcript cache, hardware encode auto.
- Uploaded voice + all Audio to Video settings are saved on the studio
  automatically: switch pages or reload, nothing is lost. Making keeps
  going in the background and percent reattaches.
- 2D Sketch templates draw progressively scene by scene (pencil line
  reveal), demos show the drawing.
- Duplicate templates removed: 101 -> 87 distinct styles.


NEW IN v7.21 - DASHBOARD
- Demo video first at the top of the dashboard, with big colourful MJS Studio branding.
- Stylish feature cards below the demo: Voice Generator, Voice Clone, Audio to Video,
  87 Templates including 2D Sketch, Editor, Captions, Bulk Images and Recent Videos.
  Clicking a card opens that page.
- Popular Templates below with attractive motion-demo pictures and short descriptions.
- WhatsApp +923081612468 and mjsoomro11@gmail.com contact buttons on the dashboard.
- Now Making and Recent Videos stay visible; Dark and Light contrast kept strong.


NEW IN v7.21 - ADMIN LOGIN EMAIL
- Admin login email updated (owner only, not shown to buyers).
- Contact/show email stays mjsoomro11@gmail.com (dashboard, sidebar, About, owner line). WhatsApp +923081612468 unchanged.
- If an old users.json has the previous admin, it is migrated automatically to the new admin email with the same password.

NEW IN v7.21 - LICENSE + LIBRARY + CLEAN TEMPLATES
- Buyer cannot become admin. Admin is only the computer with admin.key in the MJS-Studio folder. Never send admin.key to anyone.
- Admin: add buyer email + plan + days -> you get a license code. Send it to the buyer.
- Buyer: paste the license code in the Email box and create your own password.
- Renew: press Extend in Admin, send the new code. Editing users.json dates does not extend access.
- 23 clean professional templates. Style stays strict: 2D is 2D, 3D is 3D, sketch draws, natural is natural. Mix alternates picture/video.
- Built-in picture and motion-clip library plus free CC0 sources, cache and fallbacks, so making does not stop on a service limit.
- One Click Voice + Video, Voice Only, Video Only. Captions now or later. Pause/Resume/Cancel on Scene Board.
- Dashboard demo rotates: a different made-with-MJS demo each open.
- Contact: mjsoomro11@gmail.com, WhatsApp +923081612468.

NEW IN v7.21 - ADMIN LOGIN FIX
Admin key holder can always set or reset the admin password from the login screen (Admin: set / reset password), fresh install or old users.json. Keep admin.key only on the owner computer, never send to buyers.
