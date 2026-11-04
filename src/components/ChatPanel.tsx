'use client';

import ChatIcon from '@mui/icons-material/ChatBubbleOutlineOutlined';
import CloseIcon from '@mui/icons-material/Close';
import DeleteSweepIcon from '@mui/icons-material/DeleteSweep';
import SendIcon from '@mui/icons-material/Send';
import StopIcon from '@mui/icons-material/Stop';
import VisibilityOffIcon from '@mui/icons-material/VisibilityOff';
import Alert from '@mui/material/Alert';
import Box from '@mui/material/Box';
import Drawer from '@mui/material/Drawer';
import Fab from '@mui/material/Fab';
import IconButton from '@mui/material/IconButton';
import Paper from '@mui/material/Paper';
import Stack from '@mui/material/Stack';
import TextField from '@mui/material/TextField';
import Tooltip from '@mui/material/Tooltip';
import Typography from '@mui/material/Typography';
import { type SyntheticEvent, useEffect, useRef, useState } from 'react';
import Markdown from 'react-markdown';
import remarkGfm from 'remark-gfm';

import { streamChat } from '@/lib/chat';
import { useStatus } from '@/lib/queries';
import { useUIStore } from '@/lib/store';
import type { ChatTurn } from '@/lib/types';

const Bubble = ({ turn }: { turn: ChatTurn }) => (
  <Paper
    sx={{
      '& p': { my: 0.5 },
      '& table': { borderCollapse: 'collapse', fontSize: 13 },
      '& td, & th': { border: 1, borderColor: 'divider', px: 0.75 },
      alignSelf: turn.role === 'user' ? 'flex-end' : 'flex-start',
      bgcolor: turn.role === 'user' ? 'primary.main' : 'background.default',
      color: turn.role === 'user' ? 'primary.contrastText' : 'text.primary',
      maxWidth: '90%',
      overflowX: 'auto',
      px: 1.5,
      py: 1,
    }}
    variant={turn.role === 'user' ? 'elevation' : 'outlined'}
  >
    {turn.role === 'user' ? (
      <Typography sx={{ whiteSpace: 'pre-wrap' }} variant="body2">
        {turn.content}
      </Typography>
    ) : (
      <Box sx={{ typography: 'body2' }}>
        <Markdown remarkPlugins={[remarkGfm]}>{turn.content || '…'}</Markdown>
      </Box>
    )}
  </Paper>
);

export default function ChatPanel() {
  const { data: status } = useStatus();
  const { chatHidden, chatOpen, setChatHidden, setChatOpen } = useUIStore();
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [input, setInput] = useState('');
  const [error, setError] = useState('');
  const [abort, setAbort] = useState<AbortController | null>(null);
  const bottom = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottom.current?.scrollIntoView({ block: 'end' });
  }, [turns]);

  if (!status?.chat_enabled || chatHidden) {
    return null;
  }

  const send = async (event: SyntheticEvent) => {
    event.preventDefault();
    const text = input.trim();
    if (!text || abort) {
      return;
    }
    const history: ChatTurn[] = [...turns, { content: text, role: 'user' }];
    setTurns([...history, { content: '', role: 'assistant' }]);
    setInput('');
    setError('');
    const controller = new AbortController();
    setAbort(controller);
    const appendText = (piece: string) =>
      setTurns((current) =>
        current.map((turn, i) =>
          i === current.length - 1 ? { ...turn, content: turn.content + piece } : turn,
        ),
      );
    try {
      await streamChat(history, { onDelta: appendText, onError: setError }, controller.signal);
    } catch (e) {
      if (!(e instanceof DOMException && e.name === 'AbortError')) {
        setError(e instanceof Error ? e.message : String(e));
      }
    } finally {
      setAbort(null);
      // Drop an empty reply. The server rejects a conversation with an empty message.
      setTurns((current) => (current.at(-1)?.content ? current : current.slice(0, -1)));
    }
  };

  return (
    <>
      {!chatOpen && (
        <Fab
          aria-label="Open chat"
          color="primary"
          onClick={() => setChatOpen(true)}
          sx={{ bottom: 24, position: 'fixed', right: 24 }}
        >
          <ChatIcon />
        </Fab>
      )}
      <Drawer
        anchor="right"
        open={chatOpen}
        slotProps={{ paper: { sx: { width: { sm: 420, xs: '100%' } } } }}
        variant="persistent"
      >
        <Stack sx={{ height: '100%' }}>
          <Stack
            direction="row"
            sx={{ alignItems: 'center', borderBottom: 1, borderColor: 'divider', px: 2, py: 1 }}
          >
            <Typography sx={{ flexGrow: 1, fontWeight: 600 }}>Ask about your projects</Typography>
            <Tooltip title="Clear conversation">
              <span>
                <IconButton
                  aria-label="Clear conversation"
                  disabled={Boolean(abort)}
                  onClick={() => setTurns([])}
                >
                  <DeleteSweepIcon />
                </IconButton>
              </span>
            </Tooltip>
            <Tooltip title="Hide chat (restore from the account menu)">
              <IconButton aria-label="Hide chat" onClick={() => setChatHidden(true)}>
                <VisibilityOffIcon />
              </IconButton>
            </Tooltip>
            <Tooltip title="Close">
              <IconButton aria-label="Close chat" onClick={() => setChatOpen(false)}>
                <CloseIcon />
              </IconButton>
            </Tooltip>
          </Stack>
          <Stack spacing={1} sx={{ flexGrow: 1, overflowY: 'auto', p: 2 }}>
            {!turns.length && (
              <Typography color="textSecondary" variant="body2">
                Ask which projects have failing CI, which need a release, or anything else in the
                table.
              </Typography>
            )}
            {turns.map((turn, index) => (
              // Turns have no identity beyond their position in the conversation.
              // eslint-disable-next-line react/no-array-index-key
              <Bubble key={index} turn={turn} />
            ))}
            {error && <Alert severity="error">{error}</Alert>}
            <div ref={bottom} />
          </Stack>
          <Stack
            component="form"
            direction="row"
            onSubmit={(e) => void send(e)}
            spacing={1}
            sx={{ borderColor: 'divider', borderTop: 1, p: 1.5 }}
          >
            <TextField
              fullWidth
              maxRows={6}
              multiline
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                  e.preventDefault();
                  e.currentTarget.closest('form')?.requestSubmit();
                }
              }}
              placeholder="Message"
              size="small"
              value={input}
            />
            {abort ? (
              <IconButton aria-label="Stop" onClick={() => abort.abort()}>
                <StopIcon />
              </IconButton>
            ) : (
              <IconButton aria-label="Send" disabled={!input.trim()} type="submit">
                <SendIcon />
              </IconButton>
            )}
          </Stack>
        </Stack>
      </Drawer>
    </>
  );
}
