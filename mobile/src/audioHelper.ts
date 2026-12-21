import { createAudioPlayer, setAudioModeAsync } from 'expo-audio';
import { File, Paths } from 'expo-file-system';

const B64 = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/';

function decodeBase64(b64: string): Uint8Array {
  const clean = b64.replace(/[^A-Za-z0-9+/=]/g, '');
  const len = clean.length;
  const pad = clean.endsWith('==') ? 2 : clean.endsWith('=') ? 1 : 0;
  const out = new Uint8Array((len * 3) / 4 - pad);
  let p = 0;
  for (let i = 0; i < len; i += 4) {
    const a = B64.indexOf(clean[i]);
    const b = B64.indexOf(clean[i + 1]);
    const c = B64.indexOf(clean[i + 2]);
    const d = B64.indexOf(clean[i + 3]);
    out[p++] = (a << 2) | (b >> 4);
    if (c >= 0 && clean[i + 2] !== '=') out[p++] = ((b & 15) << 4) | (c >> 2);
    if (d >= 0 && clean[i + 3] !== '=') out[p++] = ((c & 3) << 6) | d;
  }
  return out;
}

let activePlayer: ReturnType<typeof createAudioPlayer> | null = null;

export async function playBase64Wav(base64Wav: string): Promise<void> {
  await setAudioModeAsync({ playsInSilentMode: true, allowsRecording: false });
  const file = new File(Paths.cache, `coach_tts_${Date.now()}.wav`);
  file.create({ overwrite: true });
  file.writeSync(decodeBase64(base64Wav));
  if (activePlayer) {
    activePlayer.pause();
    activePlayer.remove();
  }
  activePlayer = createAudioPlayer(file.uri);
  activePlayer.play();
}
