export interface IntroProps {
  enabled: boolean;
  durationInFrames: number;
  badge: string;
  headline: string;
  subheadline: string;
}

export interface SubtitleCue {
  startOffsetFrame: number;
  endOffsetFrame: number;
  text: string;
  textZh?: string;
}

export interface ShotItemProps {
  shotId: string;
  chapter: string;
  engine: 'manim' | 'blender';
  videoSrc: string;
  startFrame: number;
  durationInFrames: number;
  subtitle: string;
  subtitleZh?: string;
  cues?: SubtitleCue[];
  calloutLabel?: string;
}

export interface OutroProps {
  enabled: boolean;
  durationInFrames: number;
  takeaway: string;
  citation: string;
}

export interface PaperEpisodeProps {
  episodeId: string;
  fps: number;
  width: number;
  height: number;
  totalFrames: number;
  intro: IntroProps;
  shots: ShotItemProps[];
  outro: OutroProps;
}
