using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Threading.Tasks;
using Unity.Collections;
using UnityEngine;
using UnityEngine.Experimental.Rendering;
using UnityEngine.Rendering;

namespace GangFight
{
    // Records trailer footage of a stage. With --gf-reel <folder> the clock advances exactly one frame of
    // --gf-reel-fps (60) per rendered frame, so the footage is smooth however long each capture takes. Every frame
    // the main view is drawn offscreen at --gf-reel-size (2560x1440, 4x MSAA) and saved as a numbered JPEG, and the
    // game's mix goes to sonido.wav. The clip starts at --gf-reel-from game seconds and lasts --gf-reel-length.
    // --gf-reel-orbit <seconds> opens with a slow orbit around the stage that glides into the match camera.
    // --gf-reel-music off mutes the music so one continuous track can be laid over the edit; --gf-reel-music solo
    // keeps only the music, restarted on the first frame. --gf-reel-audio-only skips the frames.
    [DefaultExecutionOrder(5000)] // After CameraRig moves the camera, before Mirror reads it.
    internal sealed class StageReel : MonoBehaviour
    {
        // Establishing orbit: degrees around the match camera's heading, degrees above the horizon, meters.
        private readonly struct Shot
        {
            public readonly float YawFrom, YawTo, PitchFrom, PitchTo, DistanceFrom, DistanceTo, Focus;

            public Shot(float yawFrom, float yawTo, float pitchFrom, float pitchTo, float distanceFrom, float distanceTo, float focus = 1)
            {
                YawFrom = yawFrom;
                YawTo = yawTo;
                PitchFrom = pitchFrom;
                PitchTo = pitchTo;
                DistanceFrom = distanceFrom;
                DistanceTo = distanceTo;
                Focus = focus;
            }
        }

        private static Shot ShotOf(Stage stage) => stage.Id switch
        {
            "coliseo" => new Shot(60, 12, 10, 22, 15, 11.5f),
            "azotea" => new Shot(70, 15, 12, 24, 16, 13),
            "templo" => new Shot(65, 15, 12, 24, stage.HalfSize * 1.5f + 8, stage.HalfSize * 1.2f + 7),
            "cenote" => new Shot(-70, -15, 10, 22, 12.5f, 11),
            "volcan" => new Shot(60, 12, 18, 28, 16, 12.5f),
            // Look down the gorge: from the side the cliffs fill the frame.
            "barranca" => new Shot(-22, -4, 5, 18, 17, 13.5f),
            _ => new Shot(-70, -15, 12, 22, stage.HalfSize * 1.5f + 8, stage.HalfSize * 1.2f + 7)
        };

        private string folder, music;
        private float from, length, orbit;
        private int width, height, frame, channels;
        private bool audioOnly, recording, finished;
        private RenderTexture target, resolved;
        private Stage stage;
        private FileStream sound;
        private long soundBytes;
        private readonly List<Task> pending = new();

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
        private static void Boot()
        {
            string[] args = Environment.GetCommandLineArgs();
            string folder = RunOptions.Read(args, "--gf-reel");
            if (folder == null)
                return;
            var host = new GameObject("Grabación");
            DontDestroyOnLoad(host);
            host.AddComponent<StageReel>().Setup(folder, args);
        }

        private static float Number(string text) => float.Parse(text, CultureInfo.InvariantCulture);

        private void Setup(string path, string[] args)
        {
            folder = path;
            Directory.CreateDirectory(folder);
            from = Number(RunOptions.Read(args, "--gf-reel-from", "0.5"));
            length = Number(RunOptions.Read(args, "--gf-reel-length", "12"));
            orbit = Number(RunOptions.Read(args, "--gf-reel-orbit", "0"));
            string[] size = RunOptions.Read(args, "--gf-reel-size", "2560x1440").Split('x');
            width = int.Parse(size[0]);
            height = int.Parse(size[1]);
            music = RunOptions.Read(args, "--gf-reel-music", "on");
            audioOnly = Array.IndexOf(args, "--gf-reel-audio-only") >= 0;
            Time.captureFramerate = int.Parse(RunOptions.Read(args, "--gf-reel-fps", "60"));
            Application.runInBackground = true;
        }

        private void LateUpdate()
        {
            if (finished)
                return;
            float t = Time.time - from;
            if (t < 0)
                return;
            if (!recording)
                Begin();
            if (t >= length)
            {
                finished = true;
                StartCoroutine(Finish());
                return;
            }
            Camera view = Camera.main;
            if (!audioOnly && view)
            {
                Pose(view, t);
                StartCoroutine(Shoot(view, frame));
            }
            frame++;
            RecordSound();
        }

        private void Begin()
        {
            recording = true;
            stage = FindAnyObjectByType<StageMarker>()?.Stage;
            if (!audioOnly)
            {
                target = new RenderTexture(width, height, 24, RenderTextureFormat.ARGB32) { antiAliasing = 4, name = "Grabación" };
                resolved = new RenderTexture(width, height, 0, RenderTextureFormat.ARGB32) { name = "Grabación resuelta" };
                Mirror.Reference = new Vector2Int(width, height);
            }
            channels = AudioSettings.speakerMode switch
            {
                AudioSpeakerMode.Mono => 1,
                AudioSpeakerMode.Quad => 4,
                AudioSpeakerMode.Surround => 5,
                AudioSpeakerMode.Mode5point1 => 6,
                AudioSpeakerMode.Mode7point1 => 8,
                _ => 2
            };
            if (AudioRenderer.Start())
            {
                sound = new FileStream(Path.Combine(folder, "sonido.wav"), FileMode.Create);
                sound.Write(new byte[44], 0, 44);
            }
            else
                Debug.LogWarning("GANGFIGHT_REEL sin audio");
            // The music has no handle outside Sfx; find its looping source by clip name.
            foreach (AudioSource source in FindObjectsByType<AudioSource>(FindObjectsSortMode.None))
            {
                bool isMusic = source.clip && source.clip.name == "música";
                if (music == "off" && isMusic)
                    source.mute = true;
                else if (music == "solo" && isMusic)
                {
                    source.Stop();
                    source.Play();
                }
                else if (music == "solo")
                    source.mute = true;
            }
        }

        // Orbit the stage, then blend into wherever the match camera already is so the cut never jumps.
        private void Pose(Camera view, float t)
        {
            if (orbit <= 0 || stage == null || t >= orbit)
                return;
            Shot shot = ShotOf(stage);
            float u = t / orbit;
            Vector3 heading = stage.CameraDirection;
            heading.y = 0;
            heading.Normalize();
            float pitch = Mathf.Lerp(shot.PitchFrom, shot.PitchTo, u) * Mathf.Deg2Rad;
            Vector3 direction = Quaternion.Euler(0, Mathf.Lerp(shot.YawFrom, shot.YawTo, u), 0) * heading * Mathf.Cos(pitch) +
                Vector3.up * Mathf.Sin(pitch);
            Vector3 focus = stage.Center + Vector3.up * shot.Focus;
            Vector3 position = focus + direction * Mathf.Lerp(shot.DistanceFrom, shot.DistanceTo, u) * stage.CameraDistanceScale;
            Quaternion rotation = Quaternion.LookRotation(focus - position, Vector3.up);
            float glide = Mathf.Min(2, orbit * .4f);
            float w = Mathf.SmoothStep(0, 1, (t - (orbit - glide)) / glide);
            Transform pose = view.transform;
            pose.SetPositionAndRotation(Vector3.Lerp(position, pose.position, w), Quaternion.Slerp(rotation, pose.rotation, w));
        }

        private IEnumerator Shoot(Camera view, int index)
        {
            // Draw after every script has moved things for this frame, as the game's own captures do.
            yield return new WaitForEndOfFrame();
            var request = new RenderPipeline.StandardRequest { destination = target };
            if (RenderPipeline.SupportsRenderRequest(view, request))
                RenderPipeline.SubmitRenderRequest(view, request);
            Graphics.Blit(target, resolved);
            AsyncGPUReadbackRequest readback = AsyncGPUReadback.Request(resolved, 0, TextureFormat.RGBA32);
            readback.WaitForCompletion();
            if (readback.hasError)
            {
                Debug.LogError($"GANGFIGHT_REEL no se pudo leer el cuadro {index}");
                yield break;
            }
            byte[] pixels = readback.GetData<byte>().ToArray();
            string path = Path.Combine(folder, $"cuadro-{index:D5}.jpg");
            uint w = (uint)width, h = (uint)height;
            pending.RemoveAll(task => task.IsCompleted);
            while (pending.Count > 16)
            {
                pending[0].Wait();
                pending.RemoveAt(0);
            }
            pending.Add(Task.Run(() => File.WriteAllBytes(path, ImageConversion.EncodeArrayToJPG(pixels, GraphicsFormat.R8G8B8A8_UNorm, w, h, 0, 95))));
            if (index % 120 == 0)
                Debug.Log($"GANGFIGHT_REEL cuadro={index} t={Time.time:F2}");
        }

        private void RecordSound()
        {
            if (sound == null)
                return;
            int count = AudioRenderer.GetSampleCountForCaptureFrame();
            var buffer = new NativeArray<float>(count * channels, Allocator.Temp);
            AudioRenderer.Render(buffer);
            byte[] bytes = buffer.Reinterpret<byte>(sizeof(float)).ToArray();
            buffer.Dispose();
            sound.Write(bytes, 0, bytes.Length);
            soundBytes += bytes.Length;
        }

        private IEnumerator Finish()
        {
            yield return new WaitForEndOfFrame();
            try
            {
                Task.WaitAll(pending.ToArray());
            }
            catch (AggregateException error)
            {
                Debug.LogError($"GANGFIGHT_REEL error al guardar cuadros: {error.InnerException?.Message}");
            }
            if (sound != null)
            {
                AudioRenderer.Stop();
                WriteHeader();
                sound.Dispose();
            }
            Debug.Log($"GANGFIGHT_REEL_OK cuadros={(audioOnly ? 0 : frame)} audio={soundBytes / 4 / Math.Max(1, channels)} muestras " +
                $"canales={channels} hz={AudioSettings.outputSampleRate} carpeta={folder}");
            Application.Quit();
        }

        // 32-bit float PCM.
        private void WriteHeader()
        {
            int rate = AudioSettings.outputSampleRate;
            using var header = new BinaryWriter(new MemoryStream());
            header.Write("RIFF".ToCharArray());
            header.Write((int)(36 + soundBytes));
            header.Write("WAVEfmt ".ToCharArray());
            header.Write(16);
            header.Write((short)3);
            header.Write((short)channels);
            header.Write(rate);
            header.Write(rate * channels * 4);
            header.Write((short)(channels * 4));
            header.Write((short)32);
            header.Write("data".ToCharArray());
            header.Write((int)soundBytes);
            header.Flush();
            sound.Seek(0, SeekOrigin.Begin);
            sound.Write(((MemoryStream)header.BaseStream).ToArray(), 0, 44);
        }
    }
}
