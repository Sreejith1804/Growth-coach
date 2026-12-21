import { useEffect, useState } from 'react';
import { View } from 'react-native';
import { Text } from 'react-native-paper';
import { api, WeeklyReview } from '../api';
import { BarChart, Card, EmptyState, ListRow, PrimaryButton, ScreenContainer, SecondaryButton, Status, TextField } from '../components';
import { useLoad } from '../hooks';
import { space, theme } from '../theme';

const load = () => api<WeeklyReview>('GET', '/weekly/review');

export default function Weekly() {
  const { data, run, ...state } = useLoad(load);
  const [planDraft, setPlanDraft] = useState<string[]>([]);

  useEffect(() => {
    if (data) {
      setPlanDraft(data.accepted_plan ?? data.suggested_plan ?? []);
    }
  }, [data]);

  const maxH = Math.max(...(data?.stats.hours_by_activity.map(a => Math.max(a.this_week_hours, a.last_week_hours)) ?? [1]), 1);

  return (
    <ScreenContainer title="Weekly Review">
      <Status {...state} />
      {data && (
        <>
          <Card title={`Week of ${data.week_start}`}>
            <Text variant="bodyLarge">{data.generated_text}</Text>
            <View style={{ flexDirection: 'row', justifyContent: 'space-between', marginTop: space.s }}>
              <Text>This week: {data.stats.total_hours_this_week}h</Text>
              <Text>Last week: {data.stats.total_hours_last_week}h</Text>
            </View>
            <View style={{ flexDirection: 'row', justifyContent: 'space-between' }}>
              <Text>Avg score: {data.stats.average_score ?? '-'}</Text>
              <Text>Streak: {data.stats.streak}d</Text>
              <Text>Focus: {data.stats.focused_share !== null ? `${Math.round(data.stats.focused_share * 100)}%` : '-'}</Text>
            </View>
            <SecondaryButton onPress={() => run(() => api('POST', `/weekly/review/regenerate?week_start=${data.week_start}`))}>
              Regenerate summary
            </SecondaryButton>
          </Card>

          <Card title="Hours vs last week">
            {data.stats.hours_by_activity.length ? (
              <BarChart
                items={data.stats.hours_by_activity.map(a => ({
                  label: a.activity,
                  valueLabel: `${a.this_week_hours}h (last: ${a.last_week_hours}h, ${a.delta_hours >= 0 ? '+' : ''}${a.delta_hours}h)`,
                  ratio: a.this_week_hours / maxH,
                }))}
              />
            ) : (
              <EmptyState message="No activity hours logged this week." />
            )}
          </Card>

          <Card title="3 things kept doing">
            {data.stats.kept_doing.length ? (
              data.stats.kept_doing.map((item, i) => <ListRow key={i} title={item} checked />)
            ) : (
              <EmptyState message="Nothing completed yet this week." />
            )}
          </Card>

          <Card title="3 things kept skipping">
            {data.stats.kept_skipping.length ? (
              data.stats.kept_skipping.map((item, i) => <ListRow key={i} title={item} checked={false} />)
            ) : (
              <EmptyState message="No skipped priorities recorded." />
            )}
          </Card>

          {planDraft.length > 0 && (
            <Card title="Next week’s suggested plan">
              {planDraft.map((p, idx) => (
                <TextField
                  key={idx}
                  label={`Focus ${idx + 1}`}
                  value={p}
                  onChangeText={t => setPlanDraft(planDraft.map((x, j) => (j === idx ? t : x)))}
                />
              ))}
              {data.accepted_plan && (
                <Text variant="bodySmall" style={{ color: theme.colors.primary }}>
                  Accepted for next week
                </Text>
              )}
              <PrimaryButton
                disabled={state.loading || planDraft.some(p => !p.trim())}
                onPress={() =>
                  run(() =>
                    api('PUT', `/weekly/review/accept?week_start=${data.week_start}`, {
                      accepted_plan: planDraft.map(p => p.trim()),
                    }),
                  )
                }
              >
                {data.accepted_plan ? 'Update accepted plan' : 'Accept plan'}
              </PrimaryButton>
            </Card>
          )}
        </>
      )}
    </ScreenContainer>
  );
}
