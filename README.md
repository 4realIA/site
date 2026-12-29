# dmd4life.tech

Andy Anton's site, published by DMD4Life Tech LLC. Plain HTML and CSS, no build step, served by GitHub Pages.

- `index.html` – the page
- `styles.css` – all styling: black, silver and gold to match the business card; the header, hero and footer stay dark, the rest follows the system light/dark setting
- `fonts/` – self-hosted Cormorant Garamond (headings) under the SIL Open Font License (`fonts/OFL.txt`)
- `favicon.svg` – the mountain shield; the same shield is inlined in each page's header and footer
- `CNAME` – the custom domain; change this one line to move to a new domain
- `privacy.html` – what the site and each app collect and connect to; update it (and its date) when an app starts talking to something new
- `taxpeek.html` – TaxPeek app page; its `#support` section is the App Store Support URL
- `taxpeek-privacy.html` – TaxPeek privacy policy; the App Store Privacy Policy URL
- `lugnut.html` – Lugnut app page; its `#support` section is the App Store Support URL
- `lugnut-privacy.html` – Lugnut privacy policy; the App Store Privacy Policy URL
- `ai-privacy.html` – AI privacy guide for personal accounts; recheck the settings every few months and update both "Checked" dates
- `ai-privacy.css` – extra styles for that page, including the print layout
- `ai-privacy-guide.pdf` – the page printed to PDF (Letter, background graphics on); reprint it whenever the page changes
- `news.html` – daily security news; the part between the markers is rewritten each morning
- `tools/build_news.py` – builds that part from CISA's KEV list and the feeds named at the top of the file (`tools/test_build_news.py` tests it)
- `.github/workflows/news.yml` – runs it daily; use **Run workflow** on the Actions tab to refresh by hand. If it fails, the previous page stays up
- `contact.js` – turns every `.email-slot` into an email button (address assembled at runtime); `data-inbox="apps"` uses the app support address
- `og.png` – the preview image LinkedIn and others show for links

Edit, commit, push to `main`; the site updates in about a minute.
