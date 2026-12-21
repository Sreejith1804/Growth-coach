import { useState } from 'react';
import { Alert, View } from 'react-native';
import { IconButton, ProgressBar, SegmentedButtons, Text } from 'react-native-paper';
import { api, Expense, MoneySummary, SavingsGoal } from '../api';
import { BarChart, Card, ChipPicker, EmptyState, PrimaryButton, ScreenContainer, Status, TextField } from '../components';
import { currentMonth, paiseFromRupeesInput, useLoad } from '../hooks';
import { space, theme } from '../theme';

const load = async () => {
  const month = currentMonth();
  const [summary, expenses, goals] = await Promise.all([
    api<MoneySummary>('GET', `/money/summary?month=${month}`),
    api<Expense[]>('GET', `/money/expenses?month=${month}`),
    api<SavingsGoal[]>('GET', '/money/goals'),
  ]);
  return { summary, expenses, goals };
};

export default function Money() {
  const { data, run, ...state } = useLoad(load);
  const [tab, setTab] = useState<'spend' | 'goals'>('spend');
  const [amountRs, setAmountRs] = useState('');
  const [category, setCategory] = useState('food');
  const [note, setNote] = useState('');

  // Budget form
  const [budgetRs, setBudgetRs] = useState('');
  // Goal form
  const [goalName, setGoalName] = useState('');
  const [goalTargetRs, setGoalTargetRs] = useState('');
  const [addSavedMap, setAddSavedMap] = useState<Record<number, string>>({});

  const maxSpent = Math.max(...(data?.summary.by_category.map(c => c.spent_paise) ?? [1]), 1);

  return (
    <ScreenContainer title="Money Tracker">
      <SegmentedButtons
        value={tab}
        onValueChange={v => setTab(v as 'spend' | 'goals')}
        buttons={[
          { value: 'spend', label: 'Expenses & Budget' },
          { value: 'goals', label: 'Savings Goals' },
        ]}
      />
      <Status {...state} />

      {data && tab === 'spend' && (
        <>
          <Card title="Quick Add Expense">
            <TextField
              label="Amount (₹)"
              value={amountRs}
              onChangeText={setAmountRs}
              keyboardType="decimal-pad"
              placeholder="e.g. 120 or 45.50"
            />
            <ChipPicker
              selected={category}
              onSelect={setCategory}
              options={data.summary.categories.map(c => ({ key: c, label: c }))}
            />
            <TextField label="Note (optional)" value={note} onChangeText={setNote} maxLength={200} />
            <PrimaryButton
              disabled={state.loading || paiseFromRupeesInput(amountRs) <= 0}
              onPress={() =>
                run(async () => {
                  await api('POST', '/money/expenses', {
                    amount_paise: paiseFromRupeesInput(amountRs),
                    category,
                    note: note.trim(),
                  });
                  setAmountRs('');
                  setNote('');
                })
              }
            >
              Add expense
            </PrimaryButton>
          </Card>

          {data.summary.nudges.length > 0 && (
            <Card title="Budget Alerts">
              {data.summary.nudges.map((n, i) => (
                <Text
                  key={i}
                  style={{ color: n.level === 'exceeded' ? theme.colors.error : theme.colors.tertiary }}
                >
                  {n.message}
                </Text>
              ))}
            </Card>
          )}

          <Card title={`Month overview (${data.summary.month}) · ₹${data.summary.total_rupees}`}>
            {data.summary.by_category.length ? (
              <BarChart
                items={data.summary.by_category.map(c => ({
                  label: c.category,
                  valueLabel: c.budget_rupees ? `₹${c.spent_rupees} / ₹${c.budget_rupees} (${c.percent_used}%)` : `₹${c.spent_rupees}`,
                  ratio: c.budget_paise ? c.spent_paise / c.budget_paise : c.spent_paise / maxSpent,
                  colour: c.status === 'exceeded' ? theme.colors.error : c.status === 'warning' ? '#F59E0B' : theme.colors.primary,
                }))}
              />
            ) : (
              <EmptyState message="No expenses recorded this month." />
            )}

            <View style={{ flexDirection: 'row', gap: space.s, alignItems: 'center', marginTop: space.s }}>
              <TextField
                style={{ flex: 1 }}
                label={`Monthly limit for ${category} (₹)`}
                value={budgetRs}
                onChangeText={setBudgetRs}
                keyboardType="decimal-pad"
              />
              <PrimaryButton
                disabled={paiseFromRupeesInput(budgetRs) <= 0}
                onPress={() =>
                  run(async () => {
                    await api('PUT', `/money/budgets/${category}`, {
                      monthly_limit_paise: paiseFromRupeesInput(budgetRs),
                    });
                    setBudgetRs('');
                  })
                }
              >
                Set
              </PrimaryButton>
            </View>
          </Card>

          <Card title="Expenses">
            {data.expenses.length ? (
              data.expenses.map(e => (
                <View key={e.id} style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', paddingVertical: 4 }}>
                  <View style={{ flex: 1 }}>
                    <Text variant="bodyLarge">₹{e.amount_rupees} · {e.category}</Text>
                    <Text variant="bodySmall" style={{ color: theme.colors.onSurfaceVariant }}>
                      {e.day}{e.note ? ` · ${e.note}` : ''}
                    </Text>
                  </View>
                  <IconButton
                    icon="delete-outline"
                    size={18}
                    onPress={() =>
                      Alert.alert('Delete expense?', 'Remove this entry?', [
                        { text: 'Cancel', style: 'cancel' },
                        { text: 'Delete', style: 'destructive', onPress: () => run(() => api('DELETE', `/money/expenses/${e.id}`)) },
                      ])
                    }
                  />
                </View>
              ))
            ) : (
              <EmptyState message="No expenses yet." />
            )}
          </Card>
        </>
      )}

      {data && tab === 'goals' && (
        <>
          <Card title="New Savings Goal">
            <TextField label="Goal name" value={goalName} onChangeText={setGoalName} maxLength={120} />
            <TextField label="Target amount (₹)" value={goalTargetRs} onChangeText={setGoalTargetRs} keyboardType="decimal-pad" />
            <PrimaryButton
              disabled={state.loading || !goalName.trim() || paiseFromRupeesInput(goalTargetRs) <= 0}
              onPress={() =>
                run(async () => {
                  await api('POST', '/money/goals', {
                    name: goalName.trim(),
                    target_paise: paiseFromRupeesInput(goalTargetRs),
                    saved_paise: 0,
                  });
                  setGoalName('');
                  setGoalTargetRs('');
                })
              }
            >
              Create goal
            </PrimaryButton>
          </Card>

          <Card title="Active Goals">
            {data.goals.length ? (
              data.goals.map(g => (
                <View key={g.id} style={{ gap: 6, marginBottom: space.m }}>
                  <View style={{ flexDirection: 'row', justifyContent: 'space-between' }}>
                    <Text variant="titleSmall">{g.name}</Text>
                    <Text variant="labelLarge">₹{g.saved_rupees} / ₹{g.target_rupees} ({g.progress_percent}%)</Text>
                  </View>
                  <ProgressBar progress={g.progress_percent / 100} color={theme.colors.primary} style={{ height: 8, borderRadius: 4 }} />
                  <View style={{ flexDirection: 'row', gap: space.s, alignItems: 'center' }}>
                    <TextField
                      style={{ flex: 1 }}
                      label="Update total saved (₹)"
                      value={addSavedMap[g.id] ?? ''}
                      onChangeText={t => setAddSavedMap(prev => ({ ...prev, [g.id]: t }))}
                      keyboardType="decimal-pad"
                    />
                    <PrimaryButton
                      disabled={paiseFromRupeesInput(addSavedMap[g.id] ?? '') <= 0}
                      onPress={() =>
                        run(async () => {
                          await api('PATCH', `/money/goals/${g.id}`, {
                            saved_paise: paiseFromRupeesInput(addSavedMap[g.id] ?? ''),
                          });
                          setAddSavedMap(prev => ({ ...prev, [g.id]: '' }));
                        })
                      }
                    >
                      Save
                    </PrimaryButton>
                  </View>
                </View>
              ))
            ) : (
              <EmptyState message="No savings goals yet." />
            )}
          </Card>
        </>
      )}
    </ScreenContainer>
  );
}
