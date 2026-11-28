import React from 'react';
import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {IntroProps} from '../types';
import {STUDIO_THEME} from '../theme';

export const IntroSting: React.FC<{intro: IntroProps}> = ({intro}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();

  const enter = spring({
    frame,
    fps,
    config: {damping: 18, stiffness: 110, mass: 0.8},
  });

  const fadeOut = interpolate(
    frame,
    [Math.max(1, intro.durationInFrames - 12), intro.durationInFrames],
    [1, 0],
    {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}
  );

  const lineScale = interpolate(enter, [0, 1], [0.05, 1]);
  const titleY = interpolate(enter, [0, 1], [28, 0]);

  return (
    <AbsoluteFill
      style={{
        backgroundColor: STUDIO_THEME.bgDeep,
        backgroundImage:
          'radial-gradient(circle at 22% 28%, rgba(56,189,248,0.16) 0%, transparent 48%), radial-gradient(circle at 78% 72%, rgba(167,139,250,0.14) 0%, transparent 50%)',
        justifyContent: 'center',
        alignItems: 'center',
        fontFamily: STUDIO_THEME.fontSans,
        opacity: fadeOut,
      }}
    >
      {/* Subtle geometric coordinate grid */}
      <div
        style={{
          position: 'absolute',
          inset: 64,
          border: '1px solid rgba(148, 163, 184, 0.12)',
          borderRadius: 24,
        }}
      />
      <div
        style={{
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          transform: `translateY(${titleY}px)`,
          maxWidth: 1460,
          textAlign: 'center',
          padding: '0 80px',
        }}
      >
        <div
          style={{
            padding: '10px 26px',
            borderRadius: 999,
            backgroundColor: 'rgba(56, 189, 248, 0.12)',
            border: `1px solid ${STUDIO_THEME.borderSubtle}`,
            color: STUDIO_THEME.accentCyan,
            fontSize: 22,
            fontWeight: 600,
            letterSpacing: 2.5,
            marginBottom: 28,
          }}
        >
          {intro.badge}
        </div>
        <div
          style={{
            fontSize: 74,
            fontWeight: 800,
            color: STUDIO_THEME.textPrimary,
            letterSpacing: -0.5,
            lineHeight: 1.15,
            marginBottom: 22,
          }}
        >
          {intro.headline}
        </div>
        <div
          style={{
            width: 340,
            height: 4,
            borderRadius: 4,
            background: `linear-gradient(90deg, ${STUDIO_THEME.accentCyan}, ${STUDIO_THEME.accentViolet}, ${STUDIO_THEME.accentAmber})`,
            transform: `scaleX(${lineScale})`,
            marginBottom: 24,
          }}
        />
        <div
          style={{
            fontSize: 34,
            fontWeight: 500,
            color: STUDIO_THEME.textSecondary,
            letterSpacing: 1,
          }}
        >
          {intro.subheadline}
        </div>
      </div>
    </AbsoluteFill>
  );
};
