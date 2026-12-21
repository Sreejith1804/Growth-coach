import { ComponentProps, ReactNode } from 'react';
import { ScrollView, View } from 'react-native';
import { ActivityIndicator, Button, Chip, List, ProgressBar, Surface, Text, TextInput } from 'react-native-paper';
import { space, theme } from './theme';

export const ScreenContainer = ({ title, children }: { title: string; children: ReactNode }) => (
  <ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={{ padding: space.m, gap: space.m, paddingBottom: 40 }}>
    <Text variant="headlineMedium">{title}</Text>
    {children}
  </ScrollView>
);

export const Card = ({ title, children }: { title?: string; children: ReactNode }) => (
  <Surface elevation={0} style={{ backgroundColor: theme.colors.surface, borderRadius: 16, padding: space.m, gap: space.s }}>
    {title && <Text variant="titleMedium">{title}</Text>}
    {children}
  </Surface>
);

export const PrimaryButton = (p: ComponentProps<typeof Button>) => <Button mode="contained" {...p} />;
export const SecondaryButton = (p: ComponentProps<typeof Button>) => <Button mode="outlined" {...p} />;
export const TextField = (p: ComponentProps<typeof TextInput>) => <TextInput mode="outlined" {...p} />;

export const ListRow = ({
  title,
  description,
  value,
  checked,
  onPress,
}: {
  title: string;
  description?: string;
  value?: string;
  checked?: boolean;
  onPress?: () => void;
}) => (
  <List.Item
    title={title}
    description={description}
    titleNumberOfLines={3}
    descriptionNumberOfLines={3}
    onPress={onPress}
    left={checked === undefined ? undefined : p => <List.Icon {...p} icon={checked ? 'check-circle' : 'circle-outline'} />}
    right={value ? () => <Text variant="labelLarge" style={{ alignSelf: 'center' }}>{value}</Text> : undefined}
  />
);

export const Status = ({ loading, error, retry }: { loading: boolean; error: string; retry: () => void }) => (
  <View style={{ gap: space.s }}>
    {loading && <ActivityIndicator />}
    {!!error && (
      <Card>
        <Text style={{ color: theme.colors.error }}>{error}</Text>
        <Button onPress={retry}>Retry</Button>
      </Card>
    )}
  </View>
);

export const EmptyState = ({ message }: { message: string }) => (
  <Text style={{ color: theme.colors.onSurfaceVariant }}>{message}</Text>
);

export const BarChart = ({
  items,
}: {
  items: { label: string; valueLabel: string; ratio: number; colour?: string }[];
}) => (
  <View style={{ gap: space.s }}>
    {items.map((item, idx) => (
      <View key={idx} style={{ gap: 4 }}>
        <View style={{ flexDirection: 'row', justifyContent: 'space-between' }}>
          <Text variant="bodyMedium">{item.label}</Text>
          <Text variant="labelMedium" style={{ color: theme.colors.onSurfaceVariant }}>{item.valueLabel}</Text>
        </View>
        <ProgressBar
          progress={Math.max(0, Math.min(1, item.ratio))}
          color={item.colour || theme.colors.primary}
          style={{ height: 8, borderRadius: 4, backgroundColor: '#24292F' }}
        />
      </View>
    ))}
  </View>
);

export const ScoreLineChart = ({ points }: { points: { label: string; value: number | null }[] }) => (
  <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'flex-end', height: 110, paddingTop: 12 }}>
    {points.map((pt, i) => {
      const h = pt.value !== null ? Math.max(8, Math.round((pt.value / 100) * 72)) : 6;
      return (
        <View key={i} style={{ alignItems: 'center', flex: 1, gap: 4 }}>
          <Text variant="labelSmall" style={{ color: theme.colors.onSurfaceVariant }}>
            {pt.value !== null ? pt.value : '-'}
          </Text>
          <View
            style={{
              width: 14,
              height: h,
              borderRadius: 7,
              backgroundColor: pt.value !== null ? theme.colors.primary : '#2A3038',
            }}
          />
          <Text variant="labelSmall" style={{ color: theme.colors.onSurfaceVariant }}>{pt.label}</Text>
        </View>
      );
    })}
  </View>
);

export const ChipPicker = ({
  options,
  selected,
  onSelect,
}: {
  options: { key: string; label: string; colour?: string }[];
  selected: string;
  onSelect: (key: string) => void;
}) => (
  <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: space.s }}>
    {options.map(opt => (
      <Chip
        key={opt.key}
        selected={selected === opt.key}
        onPress={() => onSelect(opt.key)}
        style={selected === opt.key && opt.colour ? { borderColor: opt.colour, borderWidth: 1 } : undefined}
      >
        {opt.label}
      </Chip>
    ))}
  </View>
);
