using UnityEditor;
using UnityEngine;

namespace GangFight.Editor
{
    // Import settings for the baked sounds (see /sonido). Hits, steps and menus stay uncompressed so their attack is exact and
    // they start at once; longer effects are compressed in the build and unpacked when the game loads; music and ambience
    // are decoded while they play.
    internal sealed class SoundImport : AssetPostprocessor
    {
        private const string Folder = "Assets/GangFight/Resources/Sonidos/";

        private void OnPreprocessAudio()
        {
            if (!assetPath.StartsWith(Folder))
                return;
            string family = assetPath.Substring(Folder.Length).Split('/')[0];
            bool loop = family is "musica" or "ambiente", exact = family is "golpes" or "aire" or "manos" or "suelo" or "menu";
            var importer = (AudioImporter)assetImporter;
            importer.loadInBackground = true;
            AudioImporterSampleSettings settings = importer.defaultSampleSettings;
            settings.loadType = loop ? AudioClipLoadType.CompressedInMemory : AudioClipLoadType.DecompressOnLoad;
            settings.compressionFormat = exact ? AudioCompressionFormat.PCM : AudioCompressionFormat.Vorbis;
            settings.quality = loop ? .8f : .9f;
            settings.preloadAudioData = !loop;
            settings.sampleRateSetting = AudioSampleRateSetting.PreserveSampleRate;
            importer.defaultSampleSettings = settings;
        }
    }
}
