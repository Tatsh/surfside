import CancelIcon from '@mui/icons-material/Cancel';
import CheckCircleIcon from '@mui/icons-material/CheckCircle';
import HelpOutlineIcon from '@mui/icons-material/HelpOutlineOutlined';
import PendingIcon from '@mui/icons-material/Pending';
import type { SvgIconProps } from '@mui/material/SvgIcon';
import Tooltip from '@mui/material/Tooltip';

import { conclusionHealth, type Health } from '@/lib/format';

const ICONS = {
  failure: { color: 'error', Icon: CancelIcon },
  none: { color: 'disabled', Icon: HelpOutlineIcon },
  running: { color: 'info', Icon: PendingIcon },
  success: { color: 'success', Icon: CheckCircleIcon },
} as const;

export const HealthIcon = ({
  health,
  title,
  ...props
}: { health: Health; title?: string } & SvgIconProps) => {
  const { color, Icon } = ICONS[health];
  const icon = <Icon color={color} fontSize="small" {...props} />;
  return title ? <Tooltip title={title}>{icon}</Tooltip> : icon;
};

export const ConclusionIcon = ({ conclusion, status }: { conclusion: string; status?: string }) => (
  <HealthIcon
    health={conclusionHealth(conclusion, status)}
    title={status && status !== 'completed' ? status.replace('_', ' ') : conclusion || 'no runs'}
  />
);
