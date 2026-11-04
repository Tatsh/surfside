import Avatar from '@mui/material/Avatar';

import { nameHue } from '@/lib/format';
import type { Project } from '@/lib/types';

export default function ProjectAvatar({ project, size = 32 }: { project: Project; size?: number }) {
  const hue = nameHue(project.name);
  return (
    <Avatar
      alt={project.name}
      sx={{
        bgcolor: `hsl(${hue} 55% 45%)`,
        fontSize: size * 0.42,
        fontWeight: 700,
        height: size,
        width: size,
      }}
      variant="rounded"
    >
      {project.name
        .split(/[-_.]/)
        .filter(Boolean)
        .slice(0, 2)
        .map((part) => part[0]?.toUpperCase())
        .join('')}
    </Avatar>
  );
}
