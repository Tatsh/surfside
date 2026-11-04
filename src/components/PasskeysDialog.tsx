'use client';

import DeleteIcon from '@mui/icons-material/DeleteOutlined';
import KeyIcon from '@mui/icons-material/Key';
import Alert from '@mui/material/Alert';
import Button from '@mui/material/Button';
import Dialog from '@mui/material/Dialog';
import DialogActions from '@mui/material/DialogActions';
import DialogContent from '@mui/material/DialogContent';
import DialogTitle from '@mui/material/DialogTitle';
import IconButton from '@mui/material/IconButton';
import List from '@mui/material/List';
import ListItem from '@mui/material/ListItem';
import ListItemText from '@mui/material/ListItemText';
import Tooltip from '@mui/material/Tooltip';

import { useAddPasskey, useDeletePasskey, usePasskeys } from '@/lib/auth';
import { relativeTime } from '@/lib/format';

export default function PasskeysDialog({ onClose, open }: { onClose: () => void; open: boolean }) {
  const { data: passkeys } = usePasskeys();
  const add = useAddPasskey();
  const remove = useDeletePasskey();
  const error = add.error ?? remove.error;
  return (
    <Dialog fullWidth maxWidth="sm" onClose={onClose} open={open}>
      <DialogTitle>Passkeys</DialogTitle>
      <DialogContent>
        {error && <Alert severity="error">{error.message}</Alert>}
        <List dense>
          {(passkeys ?? []).map((p, index) => (
            <ListItem
              key={p.id}
              secondaryAction={
                <Tooltip
                  title={passkeys?.length === 1 ? 'The last passkey cannot be removed' : 'Remove'}
                >
                  <span>
                    <IconButton
                      aria-label={`Remove passkey ${index + 1}`}
                      disabled={passkeys?.length === 1 || remove.isPending}
                      edge="end"
                      onClick={() => remove.mutate(p.id)}
                    >
                      <DeleteIcon />
                    </IconButton>
                  </span>
                </Tooltip>
              }
            >
              <ListItemText
                primary={`Passkey ${index + 1}${p.backed_up ? ' (synced)' : ''}`}
                secondary={`Added ${relativeTime(p.created_at)}, last used ${relativeTime(p.last_used_at)}`}
              />
            </ListItem>
          ))}
        </List>
      </DialogContent>
      <DialogActions>
        <Button disabled={add.isPending} onClick={() => add.mutate()} startIcon={<KeyIcon />}>
          Add a passkey
        </Button>
        <Button onClick={onClose}>Close</Button>
      </DialogActions>
    </Dialog>
  );
}
