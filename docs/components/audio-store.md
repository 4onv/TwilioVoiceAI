# Audio store

> **Status: not built.**

## 1. Purpose
Saves generated audio files and serves them over HTTPS at unguessable URLs that Conversation Relay's `play` message can fetch.

## 2. In plain words
It's **the record shelf** next to the studio. Each finished song gets a sleeve with a random label, and when Levi says "play it," Twilio grabs the record off the shelf by that label.

## 3. Why it exists
- CR's `play` message takes a **URL**, not raw audio ([docs](https://www.twilio.com/docs/voice/conversationrelay/websocket-messages#play-media-message)). Something has to host the file.
- Stored files make replays instant and free.

## 4. If it didn't exist
We'd pass ElevenLabs' response straight through, but there is no URL to give CR. Or we'd upload to a public bucket with sequential names (`song1.mp3`, `song2.mp3`), and anyone could download every caller's personal song.

## 5. When it fails at runtime
| | |
|---|---|
| **Blast radius** | T2 playback (and T2 replays). |
| **Detection** | CR `error` after `play`; HEAD check of the URL before sending `play`; disk usage > 80%. |
| **Recovery** | URL unreachable → Levi sings the T1 hook instead (always stored as text). Disk full → stop T2 (cost guard flag) and alert Lane D. |
| **TTR target** | Instant fallback to T1. |
| **Owner** | Lane D |

## 6. Interface contract
- `save(bytes, content_type="audio/mpeg") -> AudioRef{id: uuid4, path, url}`
- `GET /audio/{id}.mp3`: served by our app (static), `Cache-Control: private`, no directory listing.
- **Assumption:** CR fetches the URL from Twilio's servers, so it must be public HTTPS. Unguessable ids are the access control. Spike S1 verifies `play` works with our host and with MP3 at 44.1/48 kHz.
- **Emits:** `audio.saved{id, bytes}`, `audio.served{id}`.

## 7. Owner + definition of done
**Lane D.** Done when: ids are UUIDv4; listing is disabled (tested); a `play` of a stored file works on a live call (spike S1); files are deleted with the caller's `forget()`.
