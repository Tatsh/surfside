'use client';

import AccountCircleIcon from '@mui/icons-material/AccountCircle';
import IconButton from '@mui/material/IconButton';
import ListSubheader from '@mui/material/ListSubheader';
import Menu from '@mui/material/Menu';
import MenuItem from '@mui/material/MenuItem';
import Snackbar from '@mui/material/Snackbar';
import { useState } from 'react';

import { startGitHubSignIn, useAuthState, useDisconnectGitHub, useSignOut } from '@/lib/auth';
import { useInstallWebhooks, useStatus } from '@/lib/queries';
import { useUIStore } from '@/lib/store';

import PasskeysDialog from './PasskeysDialog';

const summarize = (counts: Record<string, number>) =>
  Object.entries(counts)
    .map(([outcome, count]) => `${count} ${outcome}`)
    .join(', ') || 'No projects';

export default function AccountMenu() {
  const [anchor, setAnchor] = useState<HTMLElement | null>(null);
  const [passkeysOpen, setPasskeysOpen] = useState(false);
  const [message, setMessage] = useState('');
  const { data: auth } = useAuthState();
  const { data: status } = useStatus();
  const signOut = useSignOut();
  const disconnect = useDisconnectGitHub();
  const install = useInstallWebhooks();
  const chatHidden = useUIStore((s) => s.chatHidden);
  const setChatHidden = useUIStore((s) => s.setChatHidden);
  const close = () => setAnchor(null);
  return (
    <>
      <IconButton aria-label="Account" color="inherit" onClick={(e) => setAnchor(e.currentTarget)}>
        <AccountCircleIcon />
      </IconButton>
      <Menu anchorEl={anchor} onClose={close} open={Boolean(anchor)}>
        <ListSubheader>{auth?.user?.display_name ?? auth?.user?.name}</ListSubheader>
        <MenuItem
          onClick={() => {
            close();
            setPasskeysOpen(true);
          }}
        >
          Passkeys
        </MenuItem>
        {auth?.github_oauth &&
          (auth.user?.github_login ? (
            <MenuItem
              onClick={() => {
                close();
                disconnect.mutate();
              }}
            >
              Disconnect GitHub ({auth.user.github_login})
            </MenuItem>
          ) : (
            <MenuItem onClick={startGitHubSignIn}>Connect GitHub</MenuItem>
          ))}
        {status?.chat_enabled && (
          <MenuItem
            onClick={() => {
              close();
              setChatHidden(!chatHidden);
            }}
          >
            {chatHidden ? 'Show chat' : 'Hide chat'}
          </MenuItem>
        )}
        {status?.manage_webhooks && (
          <MenuItem
            disabled={install.isPending}
            onClick={() => {
              close();
              install.mutate(true, {
                onError: (error) => setMessage(`Installing webhooks failed: ${error.message}`),
                onSuccess: (counts) => setMessage(`Webhooks: ${summarize(counts)}.`),
              });
            }}
          >
            Install webhooks
          </MenuItem>
        )}
        <MenuItem
          onClick={() => {
            close();
            signOut.mutate();
          }}
        >
          Sign out
        </MenuItem>
      </Menu>
      {passkeysOpen && <PasskeysDialog onClose={() => setPasskeysOpen(false)} open />}
      <Snackbar
        autoHideDuration={6000}
        message={message}
        onClose={() => setMessage('')}
        open={Boolean(message)}
      />
    </>
  );
}
