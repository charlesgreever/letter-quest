# Letter Quest

Letter Quest is a spelling adventure for early readers. Explore a 96 × 96 block island, collect glowing letters, build with mined materials and fill orders for the village. The Python server keeps one shared world for the household. The game runs in a browser with WebGL and uses a locally bundled Babylon.js engine.

## Play on your home network

Run one of these from the project folder.

```bash
docker compose up -d --build
```

```bash
./run.sh
```

The script uses Podman when installed and otherwise uses Docker. Open [the game on this computer](http://localhost:8080). On a phone or tablet on the same network, open the host computer's LAN address on port 8080, for example `http://192.168.1.25:8080`. Stop Compose with `docker compose down`. For the script, use `podman stop letter-quest` or `docker stop letter-quest`.

To run without a container, use Python 3.10 or newer.

```bash
python3 server.py
```

The server defaults to all interfaces on port 8080. Set `HOST=127.0.0.1` to play on just this computer. `PORT` changes the port and `DATA_DIR` changes the save directory. The container includes eSpeak NG. Without it, the game tries the browser's English voice.

## First adventure

1. Press **Play**. The sign shows a word. Follow the arrow to a gold letter and press **Mine** when the letter is in reach. Use the light bulb for a hint or the speaker to hear the word again.
2. Collect all the letters, swap a letter in a word chain, or find the pink heart. Each completed word earns you six coins and adds one word to the island total. Read the sentences together.
3. Look down at an outlined block and mine it. Pick a material from the bottom bar or equip it in **Bag**. Press **Build** to put it against the outlined block. In range of a letter, **Mine** collects that letter first.
4. Open **Bag** or **Shop** to craft supplies, buy and sell blocks, and fill village orders. For example, one log makes three planks. Deliver 12 planks and three stone for a 30-coin reward. Each order pays once per world.
5. Tap the region name to travel. You can always return to Willow Vale if you dig too deep.

| Shared words | Unlock | What it does |
| --- | --- | --- |
| 2 | Long pick, 12 coins | Reach two blocks farther |
| 3 | Amber Woods, west | Mine amber and craft lanterns |
| 5 | Trail boots, 22 coins | Walk faster and jump higher |
| 7 | Frost Peaks, east | Mine crystal and craft blue tiles |

| Action | Keyboard or mouse | Touch |
| --- | --- | --- |
| Walk | WASD or arrows | Left stick |
| Look | Drag the scene | Drag the scene |
| Switch view | V | Eye button |
| Mine | E or F | Mine |
| Build | Q or R | Build |
| Jump | Space | Up arrow |
| Select a material | 1–5 | Bottom bar |
| Bag and crafting | B | Bag |
| Travel | M | Region name |
| Players | P | Online count |
| Wave | H | Players → Wave |

## Play together

Open the same server address on each device and press **Play**. Up to eight players can join the island. Look for a colored outfit and nickname over each teammate. Open **Players** to set your own nickname, wave or tap **Meet** to travel beside a friend. Return to the title screen to leave.

Everyone can mine and build together. Each reader has their own letter hunt, bag and coins. New players start with eight dirt blocks, eight planks and zero coins. Mining adds blocks to your bag. Building, crafting, shopping and deliveries use your supplies. The player who fills a village order gets the reward. Everyone shares the terrain, word count, area unlocks, purchased gear and completed orders.

**Sharing a device** — Tap the name above **Play** to add or switch players. Changing your nickname in **Players** keeps your bag. The server saves the balances and the browser remembers each profile's private key. Use the same browser and server address to return to your bag. Clearing site data loses access to those profiles. Anyone who shares that browser can switch between its profiles.

**Trading** — Open **Players → Trade** next to a friend. Choose the block or coins to give and what you want back. Select **Nothing · gift** to give something away. Your friend can tap **Trade!** to review both amounts and accept or decline. You can cancel a pending offer. Items stay in each bag until acceptance, when the server checks both balances and saves the exchange in one step.

Each player can have one pending offer. A disconnect cancels it. A lost connection automatically retries. Avatars disappear after a disconnect or about 15 seconds without a check-in.

## Shared saves

The server saves the island and each player's inventory and coins in `data/world.json`. Changes appear on other active devices within a few seconds. If two changes conflict, the server keeps the first one and the second device refreshes. Retry that action on the updated island.

When upgrading from a shared inventory, open **Bag → Shared chest**. Choose how much of each old supply to take. The chest is shared, and it disappears once empty. The first successful save writes the new format. Back up the data directory before upgrading.

A new session starts at the village. The browser remembers the nickname, lesson choice, best score and sound preferences. Player positions live in server memory for the session.

Keep the `data` volume when rebuilding. To back up, stop the server and copy that directory. To start fresh while keeping lessons, move `world.json` to a backup location with the server stopped. Run a single server process per save directory.

This game is for a trusted home network. Without a PIN, the server allows joining and saving from localhost and private IPv4 addresses. To require a family PIN, set the `LETTER_QUEST_PIN` environment variable before starting the server or container. The browser prompts for the PIN and sends it in the `X-Letter-Quest-Pin` header. The PIN gates multiplayer and writes. World and lesson reads remain open. Keep the service off the public internet. The server trusts browsers to report completed spelling activities.

## Lessons

Use **Lessons** on the title screen or tap the word during play. Pick a lesson, save a shared practice list or add homework. Custom lessons take an ID such as `42b`, practice words, one word chain per line (`glum > plum > plug`), heart words and sentences. Use a new ID to keep existing lessons visible. A custom entry with a matching ID overrides the bundled lesson.

The server stores added lessons in `data/lessons.json` and spelling lists in `data/words.json` and `data/words.txt`. JSON takes priority if both lists exist. Word lists use 2–12 English letters per word. If the list cannot be saved, **Practice here** lets you play with it on that device.

The 75 bundled sets follow UFLI Foundations Home Practice (All First Grade), covering lessons from 35a through 110. Those materials are free to use and share with attribution for educational purposes only — not for sale. © University of Florida Literacy Institute.

## Development

The game and Python tests require no package installation. Run the server tests with `python3 -m unittest discover -s tests`. With Node.js 20+ installed, `npm test` runs both the gameplay and server suites. The server tests use temporary data directories and local sockets.

- `terrain.py` generates the base island. Block IDs and coordinates are persistent save data.
- `adventure.py` handles inventory, trade, upgrades, rewards and world edits.
- `server.py` serves the game, lessons, speech and world APIs.
- `multiplayer.py` and `public/live.js` exchange live player updates over the game port. If you use a reverse proxy, disable response buffering for `/api/live`.
- `public/island.js` renders exposed faces in 16 × 16 chunks. Edits rebuild only affected chunks.
- `public/game.js` coordinates play and server synchronization. Movement, controls, quests, sound and menus are separate modules.
- `public/vendor/` contains the engine, local fonts and licenses. To rebuild these assets after dependency changes, run `npm ci` and `npm run vendor`.

Code review uses [ENGINEERING_STANDARDS.md](ENGINEERING_STANDARDS.md). Cite applicable rules by ID, for example `ENG-04`.
