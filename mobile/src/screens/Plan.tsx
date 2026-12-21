import { useState } from 'react';
import { Alert, View } from 'react-native';
import { Chip, SegmentedButtons, Text } from 'react-native-paper';
import { Activity, api, ApiError, PlanHistory } from '../api';
import { Card, EmptyState, ListRow, PrimaryButton, ScoreLineChart, ScreenContainer, SecondaryButton, Status, TextField } from '../components';
import { getPlan, today, useLoad } from '../hooks';
import { space, theme } from '../theme';

const load = async () => {
  const [plan, activities, history] = await Promise.all([
    getPlan(),
    api<Activity[]>('GET', '/time/activities'),
    api<PlanHistory>('GET', '/plans/history?days=14'),
  ]);
  return { plan, activities, history };
};

export default function Plan() {
  const { data, run, ...state } = useLoad(load);
  const [tab, setTab] = useState<'today' | 'history'>('today');
  const [editing, setEditing] = useState(false);
  const [drafts, setDrafts] = useState(['', '', '']);
  const [linkedIds, setLinkedIds] = useState<(number | null)[]>([null, null, null]);
  const [overrideScore, setOverrideScore] = useState('');
  const [note, setNote] = useState('');
  const url = `/plans/${today()}`;

  const savePriorities = async (confirmClear = false) => {
    const payload = {
      priorities: drafts.map((d, i) => ({ text: d.trim(), activity_id: linkedIds[i] })),
      confirm_clear_score: confirmClear,
    };
    try {
      await api('PUT', url, payload);
      setEditing(false);
    } catch (e) {
      if (e instanceof ApiError && e.code === 'score_exists_warning') {
        Alert.alert(
          'Score already saved',
          'Re-saving priorities will clear today’s saved score. Continue?',
          [
            { text: 'Cancel', style: 'cancel' },
            { text: 'Overwrite', style: 'destructive', onPress: () => run(() => savePriorities(true)) },
          ],
        );
        return;
      }
      throw e;
    }
  };

  const plan = data?.plan ?? null;
  const showPlanner = plan === null || editing;

  return (
    <ScreenContainer title="Daily Plan & Score">
      <SegmentedButtons
        value={tab}
        onValueChange={v => setTab(v as 'today' | 'history')}
        buttons={[
          { value: 'today', label: 'Today' },
          { value: 'history', label: 'History & Streak' },
        ]}
      />
      <Status {...state} />

      {data && tab === 'today' && (
        <>
          {showPlanner && (
            <Card title="Morning planning: Pick 3 priorities">
              <Text variant="bodySmall" style={{ color: theme.colors.onSurfaceVariant }}>
                Optionally link each priority to an activity so logged focus hours count toward your nightly score.
              </Text>
              {drafts.map((d, i) => (
                <View key={i} style={{ gap: 6 }}>
                  <TextField
                    label={`Priority ${i + 1}`}
                    value={d}
                    maxLength={120}
                    onChangeText={t => setDrafts(drafts.map((x, j) => (j === i ? t : x)))}
                  />
                  <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
                    <Chip
                      compact
                      selected={linkedIds[i] === null}
                      onPress={() => setLinkedIds(linkedIds.map((x, j) => (j === i ? null : x)))}
                    >
                      No link
                    </Chip>
                    {data.activities.map(a => (
                      <Chip
                        key={a.id}
                        compact
                        selected={linkedIds[i] === a.id}
                        onPress={() => setLinkedIds(linkedIds.map((x, j) => (j === i ? a.id : x)))}
                      >
                        {a.name}
                      </Chip>
                    ))}
                  </View>
                </View>
              ))}
              <View style={{ flexDirection: 'row', gap: space.s }}>
                <PrimaryButton
                  style={{ flex: 1 }}
                  disabled={state.loading || drafts.some(d => !d.trim())}
                  onPress={() => run(() => savePriorities(false))}
                >
                  Save plan
                </PrimaryButton>
                {plan && (
                  <SecondaryButton onPress={() => setEditing(false)}>Cancel</SecondaryButton>
                )}
              </View>
            </Card>
          )}

          {plan && !editing && (
            <>
              <Card title="Today’s priorities">
                {plan.priorities.map((p, i) => {
                  const act = data.activities.find(a => a.id === p.activity_id);
                  return (
                    <ListRow
                      key={i}
                      title={p.text}
                      description={act ? `Linked: ${act.name}` : undefined}
                      checked={p.done}
                      onPress={() => run(() => api('PATCH', `${url}/priorities/${i}`, { done: !p.done }))}
                    />
                  );
                })}
                <SecondaryButton
                  onPress={() => {
                    setDrafts(plan.priorities.map(p => p.text));
                    setLinkedIds(plan.priorities.map(p => p.activity_id ?? null));
                    setEditing(true);
                  }}
                >
                  Edit priorities
                </SecondaryButton>
              </Card>

              <Card title="Night review">
                {plan.score !== null && (
                  <>
                    <Text variant="displaySmall">{plan.score}/100</Text>
                    {!!plan.computation && (
                      <Text variant="bodySmall" style={{ color: theme.colors.onSurfaceVariant }}>
                        {plan.computation}
                      </Text>
                    )}
                  </>
                )}
                <TextField
                  label="Override score (optional, 0-100)"
                  value={overrideScore}
                  onChangeText={setOverrideScore}
                  keyboardType="numeric"
                  placeholder="Leave blank to compute automatically"
                />
                <TextField
                  label={overrideScore.trim() ? 'Reason for override (required)' : 'Reflection note'}
                  value={note}
                  onChangeText={setNote}
                  placeholder={plan.note ?? ''}
                  maxLength={500}
                  multiline
                />
                <PrimaryButton
                  disabled={state.loading}
                  onPress={() =>
                    run(() => {
                      const trimmed = overrideScore.trim();
                      const body = trimmed
                        ? { score: Number(trimmed), note: note.trim() }
                        : { note: note || plan.note || '' };
                      return api('PUT', `${url}/score`, body);
                    })
                  }
                >
                  {overrideScore.trim() ? 'Save manual score' : 'Compute nightly score'}
                </PrimaryButton>
              </Card>
            </>
          )}
        </>
      )}

      {data && tab === 'history' && (
        <>
          <Card title="Streak">
            <Text variant="displaySmall">
              {data.history.streak} {data.history.streak === 1 ? 'day' : 'days'}
            </Text>
          </Card>

          <Card title="Last 7 days score">
            <ScoreLineChart
              points={data.history.weekly_chart.map(pt => ({
                label: pt.day.slice(8),
                value: pt.score,
              }))}
            />
          </Card>

          <Card title="Plan history">
            {data.history.entries.length ? (
              data.history.entries.map(e => (
                <ListRow
                  key={e.id}
                  title={`${e.day} (${e.done_count}/${e.total_count} done)`}
                  description={e.note || e.computation || undefined}
                  value={e.score !== null ? `${e.score}/100` : 'Unscored'}
                />
              ))
            ) : (
              <EmptyState message="No plan history yet." />
            )}
          </Card>
        </>
      )}
    </ScreenContainer>
  );
}
