import { useEffect, useRef, useState } from 'react';
import { View } from 'react-native';
import {
  AudioQuality,
  IOSOutputFormat,
  requestRecordingPermissionsAsync,
  setAudioModeAsync,
  useAudioRecorder,
  useAudioRecorderState,
} from 'expo-audio';
import { Button, Chip, SegmentedButtons, Switch, Text } from 'react-native-paper';
import {
  api,
  apiUpload,
  MistakeItem,
  TutorConversation,
  TutorTopic,
  TutorTurn,
  TutorTurnResponse,
} from '../api';
import { playBase64Wav } from '../audioHelper';
import { Card, ChipPicker, EmptyState, ListRow, PrimaryButton, ScreenContainer, SecondaryButton, Status, TextField } from '../components';
import { formatIstDate, useLoad } from '../hooks';
import { space, theme } from '../theme';

const RECORD_OPTIONS = {
  extension: '.m4a',
  sampleRate: 16000,
  numberOfChannels: 1,
  bitRate: 64000,
  isMeteringEnabled: true,
  android: { extension: '.m4a', outputFormat: 'mpeg4' as const, audioEncoder: 'aac' as const },
  ios: {
    extension: '.m4a',
    audioQuality: AudioQuality.MEDIUM,
    outputFormat: IOSOutputFormat.MPEG4AAC,
  },
  web: {},
};

const TOPIC_OPTIONS: { key: TutorTopic; label: string }[] = [
  { key: 'casual_chat', label: 'Casual chat' },
  { key: 'interview_practice', label: 'Interview' },
  { key: 'daily_life', label: 'Daily life' },
  { key: 'business_english', label: 'Business' },
];

const loadMeta = async () => {
  const [conversations, mistakes, settings] = await Promise.all([
    api<TutorConversation[]>('GET', '/tutor/conversations'),
    api<MistakeItem[]>('GET', '/tutor/mistakes'),
    api<{ save_audio: boolean }>('GET', '/tutor/settings'),
  ]);
  return { conversations, mistakes, settings };
};

export default function Tutor() {
  const { data, run, ...state } = useLoad(loadMeta);
  const [tab, setTab] = useState<'practice' | 'mistakes' | 'history'>('practice');
  const [topic, setTopic] = useState<TutorTopic>('casual_chat');
  const [activeConvId, setActiveConvId] = useState<number | null>(null);
  const [turns, setTurns] = useState<TutorTurn[]>([]);
  const [typedText, setTypedText] = useState('');
  const [pendingConfirm, setPendingConfirm] = useState('');
  const [lastAudioB64, setLastAudioB64] = useState<string | null>(null);
  const [localError, setLocalError] = useState('');
  const [busy, setBusy] = useState(false);

  const peakMeterRef = useRef(-160);
  const recorder = useAudioRecorder(RECORD_OPTIONS);
  const recState = useAudioRecorderState(recorder, 150);

  useEffect(() => {
    if (recState.isRecording && typeof recState.metering === 'number' && recState.metering > peakMeterRef.current) {
      peakMeterRef.current = recState.metering;
    }
  }, [recState.isRecording, recState.metering]);

  useEffect(() => {
    if (activeConvId) {
      api<{ turns: TutorTurn[] }>('GET', `/tutor/conversations/${activeConvId}`)
        .then(r => setTurns(r.turns))
        .catch(() => {});
    }
  }, [activeConvId]);

  const ensureConversation = async () => {
    if (activeConvId) return activeConvId;
    const conv = await api<TutorConversation>('POST', '/tutor/conversations', { topic });
    setActiveConvId(conv.id);
    setTurns([]);
    return conv.id;
  };

  const applyTurnResponse = async (cid: number, res: TutorTurnResponse) => {
    if (res.needs_confirmation) {
      setPendingConfirm(res.heard ?? '');
      return;
    }
    setPendingConfirm('');
    const detail = await api<{ turns: TutorTurn[] }>('GET', `/tutor/conversations/${cid}`);
    setTurns(detail.turns);
    if (res.audio_wav_base64) {
      setLastAudioB64(res.audio_wav_base64);
      playBase64Wav(res.audio_wav_base64).catch(() => {});
    }
  };

  const startRecording = async () => {
    setLocalError('');
    const perm = await requestRecordingPermissionsAsync();
    if (!perm.granted) {
      setLocalError('Microphone permission is required for voice practice.');
      return;
    }
    await setAudioModeAsync({ allowsRecording: true, playsInSilentMode: true });
    peakMeterRef.current = -160;
    await recorder.prepareToRecordAsync();
    recorder.record();
  };

  const stopAndSendRecording = async () => {
    setBusy(true);
    setLocalError('');
    try {
      await recorder.stop();
      const uri = recorder.uri;
      // Basic client-side VAD/silence guard before sending audio
      if (!uri || recState.durationMillis < 400 || (peakMeterRef.current > -160 && peakMeterRef.current < -55)) {
        setLocalError('No clear speech detected. Hold the button while speaking.');
        return;
      }
      const cid = await ensureConversation();
      const form = new FormData();
      form.append('file', { uri, name: 'turn.m4a', type: 'audio/m4a' } as unknown as Blob);
      const res = await apiUpload<TutorTurnResponse>(`/tutor/conversations/${cid}/audio`, form);
      await applyTurnResponse(cid, res);
    } catch (e) {
      setLocalError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const sendTyped = async (endpoint: 'text' | 'confirm', textVal: string) => {
    if (!textVal.trim()) return;
    setBusy(true);
    setLocalError('');
    try {
      const cid = await ensureConversation();
      const body = endpoint === 'confirm' ? { transcript: textVal.trim() } : { text: textVal.trim() };
      const res = await api<TutorTurnResponse>('POST', `/tutor/conversations/${cid}/${endpoint}`, body);
      setTypedText('');
      await applyTurnResponse(cid, res);
    } catch (e) {
      setLocalError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <ScreenContainer title="English Tutor">
      <SegmentedButtons
        value={tab}
        onValueChange={v => setTab(v as 'practice' | 'mistakes' | 'history')}
        buttons={[
          { value: 'practice', label: 'Practice' },
          { value: 'mistakes', label: 'Mistakes' },
          { value: 'history', label: 'History' },
        ]}
      />
      <Status {...state} />
      {!!localError && (
        <Card>
          <Text style={{ color: theme.colors.error }}>{localError}</Text>
        </Card>
      )}

      {tab === 'practice' && (
        <>
          <Card title="Topic">
            <ChipPicker
              selected={topic}
              onSelect={k => {
                setTopic(k as TutorTopic);
                setActiveConvId(null);
                setTurns([]);
              }}
              options={TOPIC_OPTIONS}
            />
            {activeConvId && (
              <SecondaryButton
                onPress={async () => {
                  await api('POST', `/tutor/conversations/${activeConvId}/end`);
                  setActiveConvId(null);
                  setTurns([]);
                  run();
                }}
              >
                End session & start fresh
              </SecondaryButton>
            )}
          </Card>

          <Card title="Speak or type">
            <PrimaryButton
              icon={recState.isRecording ? 'stop' : 'microphone'}
              disabled={busy}
              onPress={recState.isRecording ? stopAndSendRecording : startRecording}
            >
              {recState.isRecording ? `Stop & send (${Math.round(recState.durationMillis / 1000)}s)` : 'Tap to speak'}
            </PrimaryButton>
            {lastAudioB64 && (
              <Button icon="volume-high" mode="outlined" onPress={() => playBase64Wav(lastAudioB64)}>
                Replay tutor voice
              </Button>
            )}
            <View style={{ flexDirection: 'row', gap: space.s, alignItems: 'center' }}>
              <TextField
                style={{ flex: 1 }}
                label="Or type your message"
                value={typedText}
                onChangeText={setTypedText}
                maxLength={2000}
              />
              <Button mode="contained" disabled={busy || !typedText.trim()} onPress={() => sendTyped('text', typedText)}>
                Send
              </Button>
            </View>
          </Card>

          {!!pendingConfirm && (
            <Card title="Confirm what I heard">
              <Text variant="bodySmall" style={{ color: theme.colors.onSurfaceVariant }}>
                Confidence was low. Edit if needed before I respond:
              </Text>
              <TextField label="Transcript" value={pendingConfirm} onChangeText={setPendingConfirm} multiline />
              <View style={{ flexDirection: 'row', gap: space.s }}>
                <PrimaryButton style={{ flex: 1 }} onPress={() => sendTyped('confirm', pendingConfirm)}>
                  Confirm & send
                </PrimaryButton>
                <SecondaryButton onPress={() => setPendingConfirm('')}>Discard</SecondaryButton>
              </View>
            </Card>
          )}

          <Card title="Conversation">
            {turns.length === 0 ? (
              <EmptyState message="Tap to speak or send a message to start practicing." />
            ) : (
              turns.map(t => (
                <View key={t.id} style={{ gap: 4, paddingVertical: 6, borderBottomWidth: 0.5, borderBottomColor: theme.colors.outline }}>
                  <Chip compact style={{ alignSelf: 'flex-start' }}>
                    {t.role === 'user' ? 'You' : 'Tutor'}
                  </Chip>
                  <Text variant="bodyLarge">{t.transcript}</Text>
                  {t.correction && (
                    <View style={{ backgroundColor: '#132421', padding: space.s, borderRadius: 10, gap: 2, marginTop: 4 }}>
                      <Text variant="labelMedium" style={{ color: theme.colors.primary }}>
                        Fix ({t.correction.error_category})
                      </Text>
                      <Text variant="bodySmall">Original: {t.correction.original_sentence}</Text>
                      <Text variant="bodySmall" style={{ color: '#A7F3D0' }}>
                        Corrected: {t.correction.corrected_sentence}
                      </Text>
                      <Text variant="bodySmall">Better phrasing: {t.correction.better_phrasing}</Text>
                      <Text variant="bodySmall" style={{ color: theme.colors.onSurfaceVariant }}>
                        Why: {t.correction.reason}
                      </Text>
                    </View>
                  )}
                </View>
              ))
            )}
          </Card>
        </>
      )}

      {data && tab === 'mistakes' && (
        <Card title="Repeated mistakes">
          {data.mistakes.length ? (
            data.mistakes.map(m => (
              <ListRow
                key={m.id}
                title={`${m.category} (${m.count}x)`}
                description={`Example: "${m.example}" · Last seen ${formatIstDate(m.last_seen_at)}`}
              />
            ))
          ) : (
            <EmptyState message="No repeated mistakes recorded yet." />
          )}
        </Card>
      )}

      {data && tab === 'history' && (
        <>
          <Card title="Privacy">
            <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' }}>
              <Text style={{ flex: 1 }}>Save voice recordings in session history</Text>
              <Switch
                value={data.settings.save_audio}
                onValueChange={v => run(() => api('PUT', '/tutor/settings', { save_audio: v }))}
              />
            </View>
          </Card>
          <Card title="Past sessions">
            {data.conversations.length ? (
              data.conversations.map(c => (
                <ListRow
                  key={c.id}
                  title={`${c.topic.replace('_', ' ')} · ${formatIstDate(c.started_at)}`}
                  description={`${c.turn_count ?? 0} turns`}
                  onPress={() => {
                    setActiveConvId(c.id);
                    setTab('practice');
                  }}
                />
              ))
            ) : (
              <EmptyState message="No conversations yet." />
            )}
          </Card>
        </>
      )}
    </ScreenContainer>
  );
}
