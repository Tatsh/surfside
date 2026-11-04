'use client';

import GitHubIcon from '@mui/icons-material/GitHub';
import KeyIcon from '@mui/icons-material/Key';
import Alert from '@mui/material/Alert';
import Box from '@mui/material/Box';
import Button from '@mui/material/Button';
import Divider from '@mui/material/Divider';
import Paper from '@mui/material/Paper';
import Stack from '@mui/material/Stack';
import TextField from '@mui/material/TextField';
import Typography from '@mui/material/Typography';
import { browserSupportsWebAuthn } from '@simplewebauthn/browser';
import { type SyntheticEvent, useState } from 'react';

import { startGitHubSignIn, takeAuthError, useRegister, useSignIn } from '@/lib/auth';
import type { AuthState } from '@/lib/types';

const errorMessage = (error: unknown) =>
  error instanceof Error && error.name === 'NotAllowedError'
    ? 'The passkey prompt was cancelled or timed out.'
    : error instanceof Error
      ? error.message
      : String(error);

export default function SignIn({ state }: { state: AuthState }) {
  const signIn = useSignIn();
  const register = useRegister();
  const [name, setName] = useState('');
  const [displayName, setDisplayName] = useState('');
  const [token, setToken] = useState('');
  const [callbackError] = useState(takeAuthError);
  const supported = browserSupportsWebAuthn();
  const error = signIn.error ?? register.error;

  const onRegister = (event: SyntheticEvent) => {
    event.preventDefault();
    register.mutate({
      display_name: displayName,
      name,
      ...(state.first_user ? {} : { registration_token: token }),
    });
  };

  return (
    <Box sx={{ display: 'flex', justifyContent: 'center', pt: 8 }}>
      <Paper sx={{ maxWidth: 420, p: 4, width: '100%' }} variant="outlined">
        <Stack spacing={2}>
          <Typography variant="h5">Sign in to ultra-todo</Typography>
          {!supported && <Alert severity="warning">This browser does not support passkeys.</Alert>}
          {error && <Alert severity="error">{errorMessage(error)}</Alert>}
          {callbackError && <Alert severity="error">{callbackError}</Alert>}
          {state.github_oauth && (
            <Button
              onClick={startGitHubSignIn}
              size="large"
              startIcon={<GitHubIcon />}
              variant={state.first_user ? 'outlined' : 'contained'}
            >
              Sign in with GitHub
            </Button>
          )}
          {!state.first_user && (
            <Button
              disabled={!supported || signIn.isPending}
              onClick={() => signIn.mutate()}
              size="large"
              startIcon={<KeyIcon />}
              variant="contained"
            >
              Sign in with a passkey
            </Button>
          )}
          {state.registration_open && (
            <>
              {!state.first_user && <Divider>or create an account</Divider>}
              {state.first_user && (
                <Typography color="textSecondary" variant="body2">
                  No account exists yet. The first account is created with a passkey on this device.
                </Typography>
              )}
              <Stack component="form" onSubmit={onRegister} spacing={2}>
                <TextField
                  label="User name"
                  onChange={(e) => setName(e.target.value)}
                  required
                  size="small"
                  value={name}
                />
                <TextField
                  label="Display name"
                  onChange={(e) => setDisplayName(e.target.value)}
                  size="small"
                  value={displayName}
                />
                {!state.first_user && (
                  <TextField
                    label="Registration token"
                    onChange={(e) => setToken(e.target.value)}
                    required
                    size="small"
                    type="password"
                    value={token}
                  />
                )}
                <Button
                  disabled={!supported || register.isPending}
                  startIcon={<KeyIcon />}
                  type="submit"
                  variant={state.first_user ? 'contained' : 'outlined'}
                >
                  Create account with a passkey
                </Button>
              </Stack>
            </>
          )}
        </Stack>
      </Paper>
    </Box>
  );
}
