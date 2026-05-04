export const colors = {
  bg: {
    base:    '#080D1A',
    surface: '#0F1629',
    raised:  '#162038',
    border:  '#1E2D4A',
  },
  accent: {
    DEFAULT: '#00D4AA',
    bright:  '#06EFC2',
    dim:     '#00A884',
    muted:   '#00D4AA1A',
  },
  text: {
    primary:   '#F1F5F9',
    secondary: '#94A3B8',
    muted:     '#4A5A7A',
    inverse:   '#080D1A',
  },
  domain: {
    hr:          '#818CF8',
    safety:      '#F87171',
    maintenance: '#FB923C',
    onboarding:  '#34D399',
    action:      '#A78BFA',
    general:     '#60A5FA',
  },
  status: {
    success: '#10B981',
    warning: '#F59E0B',
    error:   '#EF4444',
    info:    '#38BDF8',
  },
  light: {
    bg: {
      base:    '#F8FAFC',
      surface: '#FFFFFF',
      raised:  '#F1F5F9',
      border:  '#E2E8F0',
    },
    text: {
      primary:   '#0F172A',
      secondary: '#475569',
      muted:     '#94A3B8',
    },
  },
} as const

export type Colors = typeof colors
