'use client';

import Alert from '@mui/material/Alert';
import Box from '@mui/material/Box';
import CircularProgress from '@mui/material/CircularProgress';
import type { ReactNode } from 'react';

import { useAuthState } from '@/lib/auth';
import { useLiveUpdates } from '@/lib/live';

import SignIn from './SignIn';

const LiveUpdates = () => {
  useLiveUpdates();
  return null;
};

/** Shows the sign-in screen until a user is signed in, then the app with live updates. */
export default function AuthGate({ children }: { children: ReactNode }) {
  const { data, error } = useAuthState();
  if (error) {
    return <Alert severity="error">Could not reach the server: {error.message}</Alert>;
  }
  if (!data) {
    return (
      <Box sx={{ display: 'flex', justifyContent: 'center', pt: 8 }}>
        <CircularProgress aria-label="Loading" />
      </Box>
    );
  }
  if (!data.user) {
    return <SignIn state={data} />;
  }
  return (
    <>
      <LiveUpdates />
      {children}
    </>
  );
}
