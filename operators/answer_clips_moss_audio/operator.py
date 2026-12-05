from pathlib import Path
from ..answer_clips.operator import AnswerClips

class AnswerClipsMossAudio(AnswerClips):
    '''Let MOSS-Audio, an audio LLM behind an OpenAI-compatible API (e.g. the OpenMOSS SGLang fork),
    answer questions about a clip's sound'''

    def _apply(self):
        ret = None

        for col in self.context['collections']:
            collection_path = col['attributes']['path']
            for video_folder_path in sorted(collection_path.iterdir()):
                if not video_folder_path.is_dir():
                    continue
                for clip_folder_path in sorted(video_folder_path.iterdir()):
                    if not clip_folder_path.is_dir():
                        continue
                    clip_path = self._get_video_file_path(clip_folder_path, direct_child_only=True)
                    if clip_path is None:
                        continue
                    self._question_clip(clip_path, collection_path, unit='sound')

        return ret

    def _get_response_from_model(self, clip_path, collection_path):
        sound_path = clip_path.with_suffix('.wav')

        if not sound_path.exists():
            return {
                'error': f'Sound file not found: {sound_path} (run extract_sound_ffmpeg first)',
                'result': '',
                'payload': {},
                'usage': {},
                'stats': {},
            }

        return self.send_prompt_to_openai_api_from_params(sound_path, collection_path)
