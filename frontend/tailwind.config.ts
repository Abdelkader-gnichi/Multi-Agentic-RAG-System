import type { Config } from 'tailwindcss'
import { colors } from './src/assets/colors'

export default {
  darkMode: 'class',
  content: [
    './index.html',
    './src/**/*.{vue,ts,tsx}',
  ],
  theme: {
    extend: {
      colors: {
        bg: {
          base:    colors.bg.base,
          surface: colors.bg.surface,
          raised:  colors.bg.raised,
          border:  colors.bg.border,
        },
        accent: {
          DEFAULT: colors.accent.DEFAULT,
          bright:  colors.accent.bright,
          dim:     colors.accent.dim,
          muted:   colors.accent.muted,
        },
        'text-primary':   colors.text.primary,
        'text-secondary': colors.text.secondary,
        'text-muted':     colors.text.muted,
        'text-inverse':   colors.text.inverse,
        domain: {
          hr:          colors.domain.hr,
          safety:      colors.domain.safety,
          maintenance: colors.domain.maintenance,
          onboarding:  colors.domain.onboarding,
          action:      colors.domain.action,
          general:     colors.domain.general,
        },
        success: colors.status.success,
        warning: colors.status.warning,
        danger:  colors.status.error,
        info:    colors.status.info,
      },
      fontFamily: {
        sans: ['Inter', 'ui-sans-serif', 'system-ui', 'sans-serif'],
        mono: ['JetBrains Mono', 'ui-monospace', 'monospace'],
      },
      animation: {
        'spin-slow':  'spin 1.5s linear infinite',
        'pulse-glow': 'pulse-glow 1.5s ease-in-out infinite',
        'slide-in-right': 'slide-in-right 0.2s ease-out',
        'slide-in-left':  'slide-in-left 0.2s ease-out',
        'slide-up':       'slide-up 0.2s ease-out',
        'fade-in':        'fade-in 0.15s ease-out',
        'scale-in':       'scale-in 0.15s ease-out',
        'blink':          'blink 1s step-end infinite',
      },
      keyframes: {
        'pulse-glow': {
          '0%, 100%': { opacity: '1', boxShadow: '0 0 0 0 rgba(0,212,170,0.4)' },
          '50%':       { opacity: '0.8', boxShadow: '0 0 0 6px rgba(0,212,170,0)' },
        },
        'slide-in-right': {
          from: { transform: 'translateX(100%)', opacity: '0' },
          to:   { transform: 'translateX(0)',    opacity: '1' },
        },
        'slide-in-left': {
          from: { transform: 'translateX(-100%)', opacity: '0' },
          to:   { transform: 'translateX(0)',     opacity: '1' },
        },
        'slide-up': {
          from: { transform: 'translateY(100%)', opacity: '0' },
          to:   { transform: 'translateY(0)',    opacity: '1' },
        },
        'fade-in': {
          from: { opacity: '0' },
          to:   { opacity: '1' },
        },
        'scale-in': {
          from: { transform: 'scale(0.95)', opacity: '0' },
          to:   { transform: 'scale(1)',    opacity: '1' },
        },
        'blink': {
          '0%, 100%': { opacity: '1' },
          '50%':      { opacity: '0' },
        },
      },
    },
  },
  plugins: [],
} satisfies Config
