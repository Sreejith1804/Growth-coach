import { useState } from 'react';
import { Alert, View } from 'react-native';
import { Button, Chip, HelperText, IconButton, Text } from 'react-native-paper';
import { Activity, api, FocusSummary, Session, WeeklyTime } from '../api';
import { BarChart, Card, ChipPicker, EmptyState, PrimaryButton, ScreenContainer, SecondaryButton, Status, TextField } from '../components';
import { clock, formatIst24h, formatIstTime, istTimeToUtcIso, today, useElapsed, useLoad } from '../hooks';
import { cancelHourlyTimerReminder, scheduleHourlyTimerReminder } from '../notifications';
import { space, theme } from '../theme';

const load = async () => {
  const [activities, cur, week, sessions, focus] = await Promise.all([
    api<Activity[]>('GET', '/time/activities'),
    api<{ session: Session | null; auto_closed_forgotten: Session | null }>('GET', '/time/current'),
    api<WeeklyTime>('GET', `/time/weekly?day=${today()}`),
    api<Session[]>('GET', '/time/sessions'),
    api<FocusSummary>('GET', `/focus/summary?day=${today()}`),
  ]);
  return { activities, cur, week, sessions, focus };
};

export default function Timer() {
  const { data, run, ...state } = useLoad(load);
  const [selectedActId, setSelectedActId] = useState<number | null>(null);
  const [note, setNote] = useState('');
  const [newActName, setNewActName] = useState('');
  const [showAddAct, setShowAddAct] = useState(false);
  const [banner, setBanner] = useState('');

  // Skippable post-stop distraction check (Module 3)
  const [pendingCheckSession, setPendingCheckSession] = useState<Session | null>(null);
  const [rating, setRating] = useState<'focused' | 'partly_focused' | 'distracted'>('focused');
  const [reason, setReason] = useState('');

  // Inline full session editor (activity, start/end HH:MM IST, note)
  const [editingSessionId, setEditingSessionId] = useState<number | null>(null);
  const [editActId, setEditActId] = useState<number | null>(null);
  const [editStart, setEditStart] = useState('');
  const [editEnd, setEditEnd] = useState('');
  const [editNote, setEditNote] = useState('');

  const running = data?.cur.session ?? null;
  const elapsed = useElapsed(running?.started_at);
  const effectiveActId = selectedActId ?? data?.activities[0]?.id ?? null;

  const groupedSessions = (data?.sessions ?? []).reduce<Record<string, Session[]>>((acc, s) => {
    (acc[s.day_ist] ??= []).push(s);
    return acc;
  }, {});

  const maxWeekSecs = Math.max(...(data?.week.activities.map(a => a.seconds) ?? [1]), 1);

  return (
    <ScreenContainer title="Timer">
      <Status {...state} />
      {!!banner && (
        <Card>
          <Text style={{ color: theme.colors.primary }}>{banner}</Text>
        </Card>
      )}
      {data?.cur.auto_closed_forgotten && (
        <Card>
          <Text style={{ color: theme.colors.tertiary }}>
            Your previous "{data.cur.auto_closed_forgotten.activity}" session exceeded 12 hours and was closed as forgotten.
          </Text>
        </Card>
      )}

      {pendingCheckSession && (
        <Card title={`Focus check: ${pendingCheckSession.activity}`}>
          <Text variant="bodySmall" style={{ color: theme.colors.onSurfaceVariant }}>
            Optional — skip anytime without affecting your timer.
          </Text>
          <ChipPicker
            selected={rating}
            onSelect={k => setRating(k as 'focused' | 'partly_focused' | 'distracted')}
            options={[
              { key: 'focused', label: 'Focused' },
              { key: 'partly_focused', label: 'Partly focused' },
              { key: 'distracted', label: 'Distracted' },
            ]}
          />
          <TextField
            label="One-line reason (optional)"
            value={reason}
            onChangeText={setReason}
            maxLength={200}
          />
          <View style={{ flexDirection: 'row', gap: space.s }}>
            <PrimaryButton
              style={{ flex: 1 }}
              onPress={() =>
                run(async () => {
                  await api('POST', '/focus/checks', {
                    session_id: pendingCheckSession.id,
                    rating,
                    reason: reason.trim() || null,
                  });
                  setPendingCheckSession(null);
                  setReason('');
                })
              }
            >
              Save check
            </PrimaryButton>
            <SecondaryButton onPress={() => { setPendingCheckSession(null); setReason(''); }}>
              Skip
            </SecondaryButton>
          </View>
        </Card>
      )}

      {data && (
        <>
          <Card title={running ? `Working on ${running.activity}` : 'Start a work session'}>
            <Text variant="displayMedium">{elapsed}</Text>
            <Text variant="bodySmall" style={{ color: theme.colors.onSurfaceVariant }}>Pick an activity:</Text>
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: space.s }}>
              {data.activities.map(act => (
                <Chip
                  key={act.id}
                  selected={effectiveActId === act.id}
                  onPress={() => setSelectedActId(act.id)}
                  style={effectiveActId === act.id ? { borderColor: act.colour, borderWidth: 1 } : undefined}
                >
                  {act.name}
                </Chip>
              ))}
              <Chip icon="plus" onPress={() => setShowAddAct(v => !v)}>Add</Chip>
            </View>

            {showAddAct && (
              <View style={{ flexDirection: 'row', gap: space.s, alignItems: 'center' }}>
                <TextField
                  style={{ flex: 1 }}
                  label="New activity name"
                  value={newActName}
                  onChangeText={setNewActName}
                  maxLength={60}
                />
                <Button
                  mode="contained"
                  disabled={!newActName.trim()}
                  onPress={() =>
                    run(async () => {
                      const created = await api<Activity>('POST', '/time/activities', { name: newActName.trim() });
                      setSelectedActId(created.id);
                      setNewActName('');
                      setShowAddAct(false);
                    })
                  }
                >
                  Save
                </Button>
              </View>
            )}

            <TextField label="Session note (optional)" value={note} onChangeText={setNote} maxLength={500} />

            <View style={{ flexDirection: 'row', gap: space.s }}>
              {running ? (
                <>
                  <PrimaryButton
                    style={{ flex: 1 }}
                    disabled={state.loading}
                    onPress={() =>
                      run(async () => {
                        const res = await api<{ session: Session; message: string | null }>('POST', '/time/stop', {
                          note: note.trim() || null,
                        });
                        await cancelHourlyTimerReminder();
                        setNote('');
                        setBanner(res.message || '');
                        setPendingCheckSession(res.session);
                      })
                    }
                  >
                    Stop timer
                  </PrimaryButton>
                  {effectiveActId && effectiveActId !== running.activity_id && (
                    <SecondaryButton
                      disabled={state.loading}
                      onPress={() =>
                        run(async () => {
                          const res = await api<{ session: Session; message: string | null }>('POST', '/time/start', {
                            activity_id: effectiveActId,
                            note: note.trim() || null,
                          });
                          await scheduleHourlyTimerReminder(res.session.activity);
                          setNote('');
                          setBanner(res.message || '');
                        })
                      }
                    >
                      Switch
                    </SecondaryButton>
                  )}
                </>
              ) : (
                <PrimaryButton
                  style={{ flex: 1 }}
                  disabled={state.loading || !effectiveActId}
                  onPress={() =>
                    run(async () => {
                      const res = await api<{ session: Session; message: string | null }>('POST', '/time/start', {
                        activity_id: effectiveActId,
                        note: note.trim() || null,
                      });
                      await scheduleHourlyTimerReminder(res.session.activity);
                      setNote('');
                      setBanner(res.message || '');
                    })
                  }
                >
                  Start timer
                </PrimaryButton>
              )}
            </View>
          </Card>

          <Card title={`Weekly Report (${clock(data.week.total_seconds)})`}>
            {data.week.activities.length ? (
              <BarChart
                items={data.week.activities.map(a => ({
                  label: a.name,
                  valueLabel: `${a.hours}h (${clock(a.seconds)})`,
                  ratio: a.seconds / maxWeekSecs,
                  colour: a.colour,
                }))}
              />
            ) : (
              <EmptyState message="No time logged this week." />
            )}

            {data.focus.total_checks > 0 && (
              <View style={{ gap: 6, marginTop: space.s }}>
                <Text variant="titleSmall">
                  Focus quality: {Math.round(data.focus.focused_share * 100)}% focused ({data.focus.total_checks} checks)
                </Text>
                {data.focus.by_activity.map((fa, idx) => (
                  <HelperText key={idx} type="info" style={{ paddingVertical: 0 }}>
                    {fa.activity}: {Math.round(fa.focused_share * 100)}% focused ({fa.focused}/{fa.total})
                  </HelperText>
                ))}
                {data.focus.by_reason.length > 0 && (
                  <Text variant="bodySmall" style={{ color: theme.colors.onSurfaceVariant }}>
                    Top distractions: {data.focus.by_reason.map(r => `${r.reason_group.replace('_', ' ')} (${r.count})`).join(', ')}
                  </Text>
                )}
              </View>
            )}
          </Card>

          <Card title="Recent sessions">
            {Object.keys(groupedSessions).length ? (
              Object.entries(groupedSessions).map(([day, rows]) => (
                <View key={day} style={{ gap: 6 }}>
                  <Text variant="labelLarge" style={{ color: theme.colors.primary }}>{day}</Text>
                  {rows.map(s => (
                    <View key={s.id} style={{ paddingVertical: 6, borderBottomWidth: 0.5, borderBottomColor: theme.colors.outline }}>
                      <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' }}>
                        <View style={{ flex: 1 }}>
                          <Text variant="bodyLarge">
                            {s.activity} {s.forgotten ? '(Forgotten >12h)' : ''}
                          </Text>
                          <Text variant="bodySmall" style={{ color: theme.colors.onSurfaceVariant }}>
                            {formatIstTime(s.started_at)} - {s.ended_at ? formatIstTime(s.ended_at) : 'Running'} · {clock(s.duration_seconds)}
                            {s.focus_rating ? ` · ${s.focus_rating.replace('_', ' ')}` : ''}
                          </Text>
                          {!!s.note && <Text variant="bodySmall">{s.note}</Text>}
                        </View>
                        <View style={{ flexDirection: 'row' }}>
                          <IconButton
                            icon="pencil-outline"
                            size={18}
                            onPress={() => {
                              setEditingSessionId(s.id);
                              setEditActId(s.activity_id);
                              setEditStart(formatIst24h(s.started_at));
                              setEditEnd(s.ended_at ? formatIst24h(s.ended_at) : '');
                              setEditNote(s.note ?? '');
                            }}
                          />
                          <IconButton
                            icon="delete-outline"
                            size={18}
                            onPress={() =>
                              Alert.alert('Delete session?', 'Remove this work session?', [
                                { text: 'Cancel', style: 'cancel' },
                                { text: 'Delete', style: 'destructive', onPress: () => run(() => api('DELETE', `/time/sessions/${s.id}`)) },
                              ])
                            }
                          />
                        </View>
                      </View>
                      {editingSessionId === s.id && (
                        <View style={{ gap: space.s, marginTop: 6 }}>
                          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
                            {data.activities.map(a => (
                              <Chip key={a.id} compact selected={editActId === a.id} onPress={() => setEditActId(a.id)}>
                                {a.name}
                              </Chip>
                            ))}
                          </View>
                          <View style={{ flexDirection: 'row', gap: space.s }}>
                            <TextField style={{ flex: 1 }} label="Start (HH:MM IST)" value={editStart} onChangeText={setEditStart} />
                            {s.ended_at && (
                              <TextField style={{ flex: 1 }} label="End (HH:MM IST)" value={editEnd} onChangeText={setEditEnd} />
                            )}
                          </View>
                          <TextField label="Edit note" value={editNote} onChangeText={setEditNote} />
                          <View style={{ flexDirection: 'row', gap: space.s }}>
                            <PrimaryButton
                              style={{ flex: 1 }}
                              onPress={() =>
                                run(async () => {
                                  const payload: Record<string, unknown> = { note: editNote };
                                  if (editActId) payload.activity_id = editActId;
                                  const sIso = istTimeToUtcIso(s.day_ist, editStart);
                                  if (sIso) payload.started_at = sIso;
                                  if (s.ended_at && editEnd.trim()) {
                                    const eIso = istTimeToUtcIso(s.day_ist, editEnd);
                                    if (eIso) payload.ended_at = eIso;
                                  }
                                  await api('PATCH', `/time/sessions/${s.id}`, payload);
                                  setEditingSessionId(null);
                                })
                              }
                            >
                              Save
                            </PrimaryButton>
                            <SecondaryButton onPress={() => setEditingSessionId(null)}>Cancel</SecondaryButton>
                          </View>
                        </View>
                      )}
                    </View>
                  ))}
                </View>
              ))
            ) : (
              <EmptyState message="No sessions logged in the past 7 days." />
            )}
          </Card>
        </>
      )}
    </ScreenContainer>
  );
}
