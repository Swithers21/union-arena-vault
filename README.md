# Union Arena Vault

Your Union Arena cards: what you own and what it's worth, master sets with every parallel and Action Point card, your
decks, the hunt for what you need, and the shop. The Union Arena version of Card Vault.

Live at **https://swithers21.github.io/union-arena-vault/**. Add it to your home screen from Safari's Share menu, or
install it from Chrome or Edge's address bar.

Where the data comes from, each night (`.github/workflows/nightly.yml`):

- **TCGplayer's catalog and prices** for the English cards, from [TCGCSV](https://tcgcsv.com), a free mirror of
  TCGplayer's API (`tools/update_tcgcsv.py`, `tools/build_data.py`).
- **The newest tournament decks**, as links, from [Union Arena Decklists](https://unionarenadecklists.com)
  (`tools/build_decks.py`). Bandai's own lists are on BANDAI TCG+, whose terms don't allow reading it automatically, so
  the app links to Bandai's page instead.

Graded prices come from PriceCharting with your own key (Settings), and grading fees from Card Vault's nightly list.
Sync between devices goes through your Google Drive (its own file, "Union Arena Vault sync.json"), with its own Google
sign-in (`oauth.html`), kept apart from Card Vault's. It has its own Google sign-in client (`CLIENT_ID` in `js/sync.js`), which needs
https://swithers21.github.io/union-arena-vault/oauth.html among its authorized redirect addresses.

Tests: `cd tests && python -m unittest discover` (needs Playwright and Pillow).

UNION ARENA is Bandai's. Card pictures are TCGplayer's. Union Arena Vault is a personal project, not made or endorsed by
Bandai or by the makers of the anime and games on the cards.
