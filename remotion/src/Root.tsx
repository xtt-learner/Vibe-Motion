import React from 'react';
import {Composition} from 'remotion';
import {PaperEpisode} from './compositions/PaperEpisode';
import {PaperEpisodeProps} from './types';

const defaultProps: PaperEpisodeProps = {
  episodeId: '001_3dgs',
  fps: 30,
  width: 1920,
  height: 1080,
  totalFrames: 180,
  intro: {
    enabled: true,
    durationInFrames: 60,
    badge: 'PAPER VIDEO STUDIO · 论文可视化',
    headline: '3D Gaussian Splatting',
    subheadline: '实时辐射场渲染的几何密码',
  },
  shots: [],
  outro: {
    enabled: true,
    durationInFrames: 60,
    takeaway: '成千上万个可微三维高斯椭球，重构真实三维世界',
    citation: 'Kerbl et al., SIGGRAPH 2023',
  },
};

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition
        id="PaperEpisode"
        component={PaperEpisode as unknown as React.FC<Record<string, unknown>>}
        durationInFrames={defaultProps.totalFrames}
        fps={defaultProps.fps}
        width={defaultProps.width}
        height={defaultProps.height}
        defaultProps={defaultProps as unknown as Record<string, unknown>}
        calculateMetadata={({props}) => {
          const p = props as unknown as PaperEpisodeProps;
          return {
            durationInFrames: Math.max(30, p.totalFrames || 180),
            fps: p.fps || 30,
            width: p.width || 1920,
            height: p.height || 1080,
          };
        }}
      />
    </>
  );
};
