# Letter Quest

Letter Quest is a spelling adventure for early readers. Explore a 192 × 192 block world, collect glowing letters, build with mined materials and fill orders for the village. The Python server keeps one shared world for the household. The game runs in a browser with WebGL and uses a locally bundled Babylon.js engine.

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

The server defaults to all interfaces on port 8080. Set `HOST=127.0.0.1` to play on just this computer. `PORT` changes the port and `DATA_DIR` changes the save directory.

## Hear the words

Open **How to play** on the title screen or the menu during play. Choose **Clear reader · US English** and tap **Preview voice**. Try **Slow** for extra time between sounds. The browser remembers these settings. During a hunt, tap the speaker beside the word to hear it twice. During reading, the speaker replays the whole sentence.

Collect a correct letter to hear its name and sound in that word. Watch the gold tiles for letters that work together, like **SH** and **EE** in **SHEEP**. A silent E is named and marked silent. After the last pickup, the game sounds out the word from left to right, then reads it naturally. Tap the speaker while the reward is visible to replay the blend. Heart words skip straight to the blend.

Letter Quest uses an offline US English pronunciation dictionary and short sound clips. The reader uses the lesson pronunciation for words like *read* in the short E lesson. Custom words with multiple readings, names and invented words can sound different from what you intend. For the full phonics experience, use Docker or install the server voice locally. If the server cannot generate speech, an available local browser voice can still say the letter name and whole word.

Docker includes [Piper](https://pypi.org/project/piper-tts/) and its [Lessac US English voice](https://huggingface.co/rhasspy/piper-voices/blob/main/en/en_US/lessac/medium/MODEL_CARD). The image downloads the model during the build. The home server generates audio locally and keeps up to 64 recent clips in memory. For a standalone Python install, install the Piper version in the Dockerfile, place the model and matching `.onnx.json` file together and set `LETTER_QUEST_VOICE` to the `.onnx` path. The game can also use eSpeak NG or a local English voice on the device.

## Take your bag to another device

1. On the device you already play on, tap the player button above **Play**. If several people share this browser, open **Players on this device** and choose the player whose bag you want to keep.
2. Choose **Create login**. Check the player and coin balance. Enter a unique player name and a 4–8 digit player PIN, repeat it and choose **Save this player**. This links the selected bag to the login. Any other local players keep their own bags.
3. Return to the title screen before moving to another device. On the other device, open the same home server and choose **Log in**. Enter your player name and PIN. The same player can play on one device at a time.
4. On a shared device, tap the signed-in name above **Play** and choose **Log out** when finished. Signing in on a new device leaves any local bags on that device intact.

Each tab remembers its login until logout, tab close, server restart or 24 hours. The player PIN is separate from the optional family PIN. Changing your nickname changes the name friends see and keeps your original login name. Use a PIN just for the game. The default LAN connection uses plain HTTP. There is no self-service PIN reset.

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
| 10 | Sun Mesa | Mine copper and shape panels with red clay |
| 10 | Vein pick, 24 coins plus 4 copper panels and 1 crystal | Mine up to eight blocks of connected natural ore in one swing |
| 14 | Petal Glen | Craft jade mosaics with jade and copper panels |
| 18 | Starfall | Combine opal, jade mosaic and basalt to make star lamps |

The three new travel spots face mine entrances. Follow the plank tracks down, look for side passages and bring ore back to the village. Place lamps to brighten nearby blocks. In the world map, the white arrow shows your position and gold squares show open destinations. Travel to get back to the surface from any depth. The build space spans 80 layers, including 24 new layers under the original island.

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
| Crops, animals and villages | G | Farm |
| Travel | M | Region name |
| Players | P | Online count |
| Wave | H | Players → Wave |

## Start a farm

1. In Willow Vale, open **Farm → Crops** and claim your free pack. Each player gets two of each seed and two wheat once. Aim at open grass or dirt to pick a spot, or let the game choose nearby soil.
2. Plant wheat, carrots or corn. They grow in 40, 50 or 60 seconds, including time away. Anyone nearby can water once to halve the remaining wait. Only the grower can harvest. Each plot yields four items and one seed to plant again.
3. Open **Animals** near a wild animal. Tame sheep with wheat, cows with carrots and hens with corn. Use **Call** to bring a distant animal to you. Two of your nearby adults of one kind can **Breed** for two more treats. Babies grow up in 90 seconds. Parents rest for two minutes. Adults produce wool, milk or eggs every 45 seconds after collection.
4. Open **Villages**, tap **Visit** and choose **Talk** near a villager. Poppy sells seeds and buys crops at Willow Market. Bea sells feed and buys animal products. At 10 shared words, visit Sol and Kit in Copper Crossing. At 14, visit Mei and Ash in Orchard Row. Their offers include building supplies and coins.

Each player can have up to 32 plots and 12 animals. Everyone can see them. Your plots, animals and produce follow your saved player across devices. You can release a nearby animal under **Manage herd**.

## Play together

Open the same server address on each device and press **Play**. Up to eight players can join the island. Look for a colored outfit and nickname over each teammate. Open **Players** to set your own nickname, wave or tap **Meet** to travel beside a friend. Return to the title screen to leave.

Everyone can mine and build together. Each reader has their own letter hunt, bag and coins. New players start with eight dirt blocks, eight planks and zero coins. Mining adds blocks to your bag. Building, crafting, shopping and deliveries use your supplies. The player who fills a village order gets the reward. Everyone shares the terrain, word count, area unlocks, purchased gear and completed orders.

**Local play** — You can keep playing without a login. The browser keeps the key for each local player. Create a login before clearing site data or changing browsers to keep access to the same bag.

**Trading** — Open **Players → Trade** next to a friend. Choose the blocks, farm goods or coins to give and what you want back. Select **Nothing · gift** to give something away. Your friend can tap **Trade!** to review both amounts and accept or decline. You can cancel a pending offer. Items stay in each bag until acceptance, when the server checks both balances and saves the exchange in one step.

Each player can have one pending offer. A disconnect cancels it. A lost connection automatically retries. Avatars disappear after a disconnect or about 15 seconds without a check-in.

## Shared saves

The server saves the island and each player's inventory and coins in `data/world.json`. It stores login names, nicknames and salted player PIN hashes in `data/profiles.json`. Keep both files together when backing up or restoring. Older worlds retain the original coordinates of each block. The server converts saved edit indices to the expanded layout on the first successful world write. Changes appear on other active devices within a few seconds. If two changes conflict, the server keeps the first one and the second device refreshes. Retry that action on the updated island.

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

- `profiles.py` links existing bags to household logins and manages temporary sessions.
- `terrain.py` generates the base island. Block IDs and coordinates are persistent save data.
- `adventure.py` handles inventory, trade, upgrades, rewards and world edits.
- `inventory.py` defines farm goods and manages balances. `farming.py` checks ownership, timers, distances and village offers.
- `reading.py` generates and caches local speech when the model is installed.
- `phonics.py` matches letter groups to sounds and sends the browser an audio clip with highlighting times. See [sound and dictionary credits](phonics_data/README.md).
- `server.py` serves the game, lessons, speech and world APIs.
- `multiplayer.py` and `public/live.js` exchange live player updates over the game port. If you use a reverse proxy, disable response buffering for `/api/live`.
- `public/island.js` renders exposed faces in 16 × 16 chunks. The browser loads nearby geometry as you travel and rebuilds affected chunks after edits.
- `public/game.js` coordinates play and server synchronization. Movement, controls, quests, sound and menus are separate modules.
- `public/vendor/` contains the engine, local fonts and licenses. To rebuild these assets after dependency changes, run `npm ci` and `npm run vendor`.

Code review uses [ENGINEERING_STANDARDS.md](ENGINEERING_STANDARDS.md). Cite applicable rules by ID, for example `ENG-04`.
