# Security policy

Do not open a public issue for a security problem. Use [private vulnerability reporting](https://github.com/KalarisLabs/blood-scraper/security/advisories/new) instead. Include the page or the command that shows the problem.

We care most about these problems:

- A page makes blood-scraper, or the browser it opens, contact a private or local address.
- A page writes or reads files outside the folders that blood-scraper uses.
- Page text appears outside the `untrusted page content` lines.
- A browser process or profile stays behind after a run.

The [known limits](README.md#safety) include DNS changes at the right moment and prompt injection inside page text. Only the latest version on `main` gets fixes.
