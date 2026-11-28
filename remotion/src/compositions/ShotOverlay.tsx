import React from 'react';
import {interpolate, useCurrentFrame} from 'remotion';
import {STUDIO_THEME} from '../theme';

export const ShotOverlay: React.FC<{
  chapter: string;
  calloutLabel?: string;
  engine: 'manim' | 'blender';
  durationInFrames: number;
}> = ({chapter, calloutLabel, engine, durationInFrames}) => {
  const frame = useCurrentFrame();

  const fade = interpolate(
    frame,
    [0, 8, Math.max(9, durationInFrames - 8), durationInFrames],
    [0, 1, 1, 0],
    {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}
  );

  const badgeAccent =
    engine === 'manim' ? STUDIO_THEME.accentCyan : STUDIO_THEME.accentAmber;

  return (
    <div
      style={{
        position: 'absolute',
        top: 36,
        left: 48,
        right: 48,
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'center',
        pointerEvents: 'none',
        opacity: fade,
        fontFamily: STUDIO_THEME.fontSans,
      }}
    >
      {/* Top-left Chapter Pill */}
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          gap: 12,
          backgroundColor: STUDIO_THEME.bgPanel,
          border: '1px solid rgba(148, 163, 184, 0.22)',
          borderRadius: 999,
          padding: '8px 22px',
        }}
      >
        <span
          style={{
            width: 10,
            height: 10,
            borderRadius: '50%',
            backgroundColor: badgeAccent,
          }}
        />
        <span
          style={{
            fontSize: 21,
            fontWeight: 600,
            color: STUDIO_THEME.textSecondary,
            letterSpacing: 0.8,
          }}
        >
          {chapter}
        </span>
      </div>

      {/* Optional Top-right Concept Callout */}
      {calloutLabel ? (
        <div
          style={{
            backgroundColor: 'rgba(15, 23, 42, 0.82)',
            border: `1px solid ${STUDIO_THEME.borderSubtle}`,
            borderRadius: 12,
            padding: '8px 20px',
            color: STUDIO_THEME.accentCyan,
            fontSize: 21,
            fontWeight: 600,
            letterSpacing: 0.5,
          }}
        >
          {calloutLabel}
        </div>
      ) : null}
    </div>
  );
};
