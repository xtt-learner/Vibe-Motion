import React from 'react';
import {interpolate, useCurrentFrame} from 'remotion';
import {SubtitleCue} from '../types';
import {STUDIO_THEME} from '../theme';

export const SubtitleOverlay: React.FC<{
  subtitle: string;
  subtitleZh?: string;
  cues?: SubtitleCue[];
  durationInFrames: number;
}> = ({subtitle, subtitleZh, cues, durationInFrames}) => {
  const frame = useCurrentFrame();

  let activeEn = subtitle;
  let activeZh = subtitleZh || '';
  if (cues && cues.length > 0) {
    const matched = cues.find(
      (c) => frame >= c.startOffsetFrame && frame <= c.endOffsetFrame
    );
    activeEn = matched ? matched.text : '';
    activeZh = matched ? matched.textZh || '' : '';
  }

  if (!activeEn && !activeZh) {
    return null;
  }

  const opacity = interpolate(
    frame,
    [0, 5, Math.max(6, durationInFrames - 5), durationInFrames],
    [0, 1, 1, 0],
    {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}
  );

  return (
    <div
      style={{
        position: 'absolute',
        left: 96,
        right: 96,
        bottom: 34,
        display: 'flex',
        justifyContent: 'center',
        pointerEvents: 'none',
        opacity,
      }}
    >
      <div
        style={{
          backgroundColor: STUDIO_THEME.bgSubtitle,
          border: '1px solid rgba(148, 163, 184, 0.25)',
          borderRadius: 16,
          padding: '12px 32px 14px 32px',
          maxWidth: 1620,
          textAlign: 'center',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          gap: 5,
          boxShadow: '0 10px 30px rgba(0, 0, 0, 0.58)',
        }}
      >
        {activeEn ? (
          <div
            style={{
              fontFamily: STUDIO_THEME.fontSans,
              fontSize: 29,
              fontWeight: 600,
              color: STUDIO_THEME.textPrimary,
              letterSpacing: 0.2,
              lineHeight: 1.28,
            }}
          >
            {activeEn}
          </div>
        ) : null}
        {activeZh ? (
          <div
            style={{
              fontFamily: STUDIO_THEME.fontSans,
              fontSize: 23,
              fontWeight: 500,
              color: '#93C5FD',
              letterSpacing: 0.6,
              lineHeight: 1.32,
            }}
          >
            {activeZh}
          </div>
        ) : null}
      </div>
    </div>
  );
};
