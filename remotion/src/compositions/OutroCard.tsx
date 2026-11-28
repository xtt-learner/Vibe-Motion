import React from 'react';
import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {OutroProps} from '../types';
import {STUDIO_THEME} from '../theme';

export const OutroCard: React.FC<{outro: OutroProps}> = ({outro}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();

  const enter = spring({
    frame,
    fps,
    config: {damping: 20, stiffness: 100},
  });

  const fadeOut = interpolate(
    frame,
    [Math.max(1, outro.durationInFrames - 15), outro.durationInFrames],
    [1, 0],
    {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}
  );

  return (
    <AbsoluteFill
      style={{
        backgroundColor: STUDIO_THEME.bgDeep,
        backgroundImage:
          'radial-gradient(circle at 50% 42%, rgba(52,211,153,0.12) 0%, transparent 55%)',
        justifyContent: 'center',
        alignItems: 'center',
        fontFamily: STUDIO_THEME.fontSans,
        opacity: enter * fadeOut,
      }}
    >
      <div
        style={{
          backgroundColor: STUDIO_THEME.bgPanel,
          border: `1px solid ${STUDIO_THEME.borderSubtle}`,
          borderRadius: 28,
          padding: '56px 76px',
          maxWidth: 1420,
          textAlign: 'center',
          boxShadow: '0 24px 64px rgba(0, 0, 0, 0.55)',
        }}
      >
        <div
          style={{
            fontSize: 22,
            fontWeight: 700,
            color: STUDIO_THEME.accentEmerald,
            letterSpacing: 3,
            marginBottom: 20,
          }}
        >
          CORE TAKEAWAY · 核心总结
        </div>
        <div
          style={{
            fontSize: 44,
            fontWeight: 700,
            color: STUDIO_THEME.textPrimary,
            lineHeight: 1.38,
            marginBottom: 32,
          }}
        >
          {outro.takeaway}
        </div>
        <div
          style={{
            fontSize: 22,
            color: STUDIO_THEME.textMuted,
            fontFamily: STUDIO_THEME.fontMono,
            borderTop: '1px solid rgba(148, 163, 184, 0.18)',
            paddingTop: 22,
          }}
        >
          Ref: {outro.citation}
        </div>
      </div>
    </AbsoluteFill>
  );
};
