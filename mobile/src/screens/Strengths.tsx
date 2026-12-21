import { useState } from 'react';
import { View } from 'react-native';
import { ProgressBar, Text } from 'react-native-paper';
import { api, ReflectionNote, StrengthsResponse } from '../api';
import { Card, EmptyState, ListRow, PrimaryButton, ScreenContainer, Status, TextField } from '../components';
import { useLoad } from '../hooks';
import { theme } from '../theme';

const load = async () => {
  const [current, reflections] = await Promise.all([
    api<StrengthsResponse>('GET', '/strengths/current'),
    api<ReflectionNote[]>('GET', '/strengths/reflections'),
  ]);
  return { current, reflections };
};

export default function Strengths() {
  const { data, run, ...state } = useLoad(load);
  const [note, setNote] = useState('');

  return (
    <ScreenContainer title="Strengths Discovery">
      <Status {...state} />
      {data && !data.current.ready && (
        <Card title="Building your baseline">
          <Text variant="bodyLarge">
            {data.current.days_logged} of 30 logged days completed ({data.current.days_remaining} days remaining).
          </Text>
          <ProgressBar progress={data.current.days_logged / 30} color={theme.colors.primary} style={{ height: 8, borderRadius: 4 }} />
          <Text variant="bodySmall" style={{ color: theme.colors.onSurfaceVariant }}>
            Keep logging sessions and daily plans for 30 days to unlock your strengths ranking.
          </Text>
        </Card>
      )}

      {data && data.current.ready && data.current.snapshot && (
        <>
          <Card title="Pattern Summary">
            <Text variant="bodyLarge">{data.current.snapshot.explanation}</Text>
            <Text variant="bodySmall" style={{ color: theme.colors.onSurfaceVariant }}>
              Period: {data.current.snapshot.period_start} to {data.current.snapshot.period_end}
            </Text>
          </Card>

          <Card title="Ranked Activities">
            {data.current.snapshot.ranked_activities.map((a, idx) => (
              <View key={idx} style={{ paddingVertical: 6, borderBottomWidth: 0.5, borderBottomColor: theme.colors.outline }}>
                <View style={{ flexDirection: 'row', justifyContent: 'space-between' }}>
                  <Text variant="titleSmall">#{idx + 1} {a.name}</Text>
                  <Text variant="labelLarge" style={{ color: theme.colors.primary }}>Score {a.strength_score}</Text>
                </View>
                <Text variant="bodySmall" style={{ color: theme.colors.onSurfaceVariant }}>
                  {a.days_active} days · Avg {a.avg_session_minutes} min · Focus {a.focused_share !== null ? `${Math.round(a.focused_share * 100)}%` : 'N/A'} · Day score {a.avg_day_score ?? 'N/A'}
                </Text>
              </View>
            ))}
          </Card>
        </>
      )}

      {data && (
        <Card title="Monthly Reflection">
          <TextField
            label="What felt energizing or draining this month?"
            value={note}
            onChangeText={setNote}
            multiline
            maxLength={2000}
          />
          <PrimaryButton
            disabled={state.loading || !note.trim()}
            onPress={() =>
              run(async () => {
                await api('POST', '/strengths/reflections', {
                  snapshot_id: data.current.snapshot?.id ?? null,
                  note: note.trim(),
                });
                setNote('');
              })
            }
          >
            Save reflection
          </PrimaryButton>
          {data.reflections.length ? (
            data.reflections.map(r => <ListRow key={r.id} title={r.month} description={r.note} />)
          ) : (
            <EmptyState message="No monthly reflections yet." />
          )}
        </Card>
      )}
    </ScreenContainer>
  );
}
