import { useState } from 'react';
import { Button, HelperText } from 'react-native-paper';
import { authenticate } from '../api';
import { PrimaryButton, ScreenContainer, TextField } from '../components';

export default function Auth({ onDone }: { onDone: () => void }) {
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const submit = async () => {
    setBusy(true); setError('');
    try { await authenticate(mode, email.trim(), password); onDone(); }
    catch (e) { setError((e as Error).message); setBusy(false); }
  };
  return (
    <ScreenContainer title={mode === 'login' ? 'Welcome back' : 'Create your account'}>
      <TextField label="Email" value={email} onChangeText={setEmail} autoCapitalize="none" keyboardType="email-address" />
      <TextField label="Password (8+ characters)" value={password} onChangeText={setPassword} secureTextEntry />
      {!!error && <HelperText type="error">{error}</HelperText>}
      <PrimaryButton loading={busy} disabled={busy || !email || password.length < 8} onPress={submit}>
        {mode === 'login' ? 'Log in' : 'Register'}
      </PrimaryButton>
      <Button onPress={() => { setMode(mode === 'login' ? 'register' : 'login'); setError(''); }}>
        {mode === 'login' ? 'New here? Register' : 'Have an account? Log in'}
      </Button>
    </ScreenContainer>
  );
}
