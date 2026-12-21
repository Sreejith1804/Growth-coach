import { ReactNode, ComponentProps } from 'react';
import { ScrollView, View } from 'react-native';
import { ActivityIndicator, Button, List, Surface, Text, TextInput } from 'react-native-paper';
import { space, theme } from './theme';

export const ScreenContainer = ({ title, children }: { title: string; children: ReactNode }) => (
  <ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={{ padding: space.m, gap: space.m }}>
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
export const TextField = (p: ComponentProps<typeof TextInput>) => <TextInput mode="outlined" {...p} />;
export const ListRow = ({ title, value, checked, onPress }:
  { title: string; value?: string; checked?: boolean; onPress?: () => void }) => (
  <List.Item title={title} titleNumberOfLines={3} onPress={onPress}
    left={checked === undefined ? undefined : p => <List.Icon {...p} icon={checked ? 'check-circle' : 'circle-outline'} />}
    right={value ? () => <Text variant="labelLarge">{value}</Text> : undefined} />
);
/** Shared loading and error states. */
export const Status = ({ loading, error, retry }: { loading: boolean; error: string; retry: () => void }) => (
  <View style={{ gap: space.s }}>
    {loading && <ActivityIndicator />}
    {!!error && <Card><Text style={{ color: theme.colors.error }}>{error}</Text><Button onPress={retry}>Retry</Button></Card>}
  </View>
);
