import React from 'react';
import {
  AbsoluteFill,
  interpolate,
  Series,
  staticFile,
  useCurrentFrame,
  Video,
} from 'remotion';
import {PaperEpisodeProps, ShotItemProps} from '../types';
import {STUDIO_THEME} from '../theme';
import {IntroSting} from './IntroSting';
import {OutroCard} from './OutroCard';
import {ShotOverlay} from './ShotOverlay';
import {SubtitleOverlay} from './SubtitleOverlay';

const ShotScene: React.FC<{shot: ShotItemProps}> = ({shot}) => {
  const frame = useCurrentFrame();
  const transitionOpacity = interpolate(
    frame,
    [0, 6, Math.max(7, shot.durationInFrames - 6), shot.durationInFrames],
    [0.15, 1, 1, 0.15],
    {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}
  );

  return (
    <AbsoluteFill
      style={{
        backgroundColor: STUDIO_THEME.bgDeep,
        opacity: transitionOpacity,
      }}
    >
      <Video
        src={staticFile(shot.videoSrc)}
        muted
        style={{
          width: '100%',
          height: '100%',
          objectFit: 'cover',
        }}
      />
      <ShotOverlay
        chapter={shot.chapter}
        calloutLabel={shot.calloutLabel}
        engine={shot.engine}
        durationInFrames={shot.durationInFrames}
      />
      <SubtitleOverlay
        subtitle={shot.subtitle}
        subtitleZh={shot.subtitleZh}
        cues={shot.cues}
        durationInFrames={shot.durationInFrames}
      />
    </AbsoluteFill>
  );
};

export const PaperEpisode: React.FC<PaperEpisodeProps> = ({
  intro,
  shots,
  outro,
}) => {
  return (
    <AbsoluteFill style={{backgroundColor: STUDIO_THEME.bgDeep}}>
      <Series>
        {intro.enabled && intro.durationInFrames > 0 ? (
          <Series.Sequence durationInFrames={intro.durationInFrames}>
            <IntroSting intro={intro} />
          </Series.Sequence>
        ) : null}

        {shots.map((shot) => (
          <Series.Sequence
            key={shot.shotId}
            durationInFrames={shot.durationInFrames}
          >
            <ShotScene shot={shot} />
          </Series.Sequence>
        ))}

        {outro.enabled && outro.durationInFrames > 0 ? (
          <Series.Sequence durationInFrames={outro.durationInFrames}>
            <OutroCard outro={outro} />
          </Series.Sequence>
        ) : null}
      </Series>
    </AbsoluteFill>
  );
};
