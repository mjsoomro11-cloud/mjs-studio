# MJS Studio Complete App — best method (size 100MB-1000MB, sab andar)
Customer sirf install karega. Python nahi, bahar se download nahi.
Andar bundle: Python runtime, saari libraries, ffmpeg, Whisper tiny+base,
Voice Clone dono models, library/templates/demo/captions.
Net sirf editing ke liye: online voices, stock clips, AI pictures, update check.

## Windows/Mac app banane ke steps (ek dafa)
1. github.com par free account banao (agar nahi hai).
2. New repository banao, naam: mjs-studio (Public rakho taake update free chale).
3. Is kit ki saari files repo mein upload karo (.github folder समेत).
4. Repo mein Actions tab -> "Build MJS Studio apps" -> Run workflow.
5. Khatam honay par neeche Artifacts mein milega:
   - Windows-Customer: MJS_Studio_Setup.exe (dost/customer ko ye do)
   - Windows-Admin, Mac-Intel-Customer, Mac-Intel-Admin, Mac-AppleSilicon-Customer
6. Mac admin app mein admin.key Application Support/MJS Studio folder mein rakho.

## Auto-update (customer ko "Update kar lo" prompt)
1. Naya version tayyar ho to GitHub repo -> Releases -> New release, tag v7.29
2. Us release mein 2 files upload karo: version.json aur MJS_Studio_Update.zip
   (update zip = app folder ki files: app.py, index.html, clone_engine.py,
    templates, library, demo — users/settings/work/models NAHI)
3. version.json mein version number, zip ka link, notes likho.
4. Customer app kholega, net hoga to upar banner aayega:
   "Update Available ... [Update kar lo]" — ek click, download+install,
   Restart button. Login/license/projects/settings mehfooz rahenge.
5. app/update_url.txt mein USERNAME ki jagah apna GitHub username likhna hai
   (ek dafa, pehli build se pehle).

## Imandar limits
- Windows exe is Linux VM par nahi ban sakta; GitHub cloud Windows machine
  banayegi (upar steps). Linux build yahan bana kar test kar liya hai: chalta hai.
- Bina paid certificate ke Windows SmartScreen "More info > Run anyway"
  aur Mac Gatekeeper right-click > Open pehli dafa aa sakta hai.
- Mobile app: same-everything mobile par nahi chal sakta — video render,
  Whisper aur clone phone par bohat bhaari hain. Mobile ke liye server
  chahiye jahan kaam ho, phone sirf screen ho (PWA/Android wrapper).
  Ye alag stage hai, pehle Windows/Mac complete app.
