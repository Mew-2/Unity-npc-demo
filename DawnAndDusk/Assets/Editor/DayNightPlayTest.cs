using System;
using System.Collections;
using System.IO;
using System.Reflection;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

[InitializeOnLoad]
public static class DayNightPlayTest
{
    const string ArmedKey = "DayNightPlayTest.armed";
    static readonly string OutDir = Path.Combine(Application.dataPath, "../dsh-day-night-test");

    static DayNightPlayTest()
    {
        if (SessionState.GetBool(ArmedKey, false))
        {
            EditorApplication.update += Tick;
        }
    }

    [MenuItem("Tools/DawnAndDusk/Run Day Night Test")]
    public static void Run()
    {
        KawaiiAnimatorBuilder.Build();
        ApartmentSceneBuilder.Build();
        SessionState.SetBool(ArmedKey, true);
        EditorSceneManager.OpenScene("Assets/_LocalTest/ArchViz/3D SCENE/ApartmentDemo.unity");
        EditorApplication.update += Tick;
        EditorApplication.EnterPlaymode();
    }

    static void Tick()
    {
        if (!EditorApplication.isPlaying || Time.timeSinceLevelLoad < 1.5f)
        {
            return;
        }
        if (SessionState.GetBool(ArmedKey + ".started", false))
        {
            return;
        }

        SessionState.SetBool(ArmedKey + ".started", true);
        var executor = UnityEngine.Object.FindObjectOfType<CommandExecutor>();
        if (executor == null)
        {
            Finish(1);
            return;
        }
        executor.StartCoroutine(CheckDayNight(executor));
    }

    static IEnumerator CheckDayNight(CommandExecutor executor)
    {
        var failures = 0;
        var dayNight = UnityEngine.Object.FindObjectOfType<DayNightController>();
        var sleep = UnityEngine.Object.FindObjectOfType<SleepController>();
        var state = UnityEngine.Object.FindObjectOfType<StateSwitcher>();
        var npc = UnityEngine.Object.FindObjectOfType<NpcAgent>();
        var driver = npc != null ? npc.GetComponentInChildren<NpcAnimationDriver>() : null;
        var client = UnityEngine.Object.FindObjectOfType<DirectorClient>();

        void Check(bool condition, string name, string detail = "")
        {
            if (!condition)
            {
                failures++;
            }
            Debug.Log($"[DayNightTest] {(condition ? "PASS" : "FAIL")} {name} {detail}");
            GameLog.Event("day_night_test", "check", name, "pass", condition ? "1" : "0", "detail", detail);
        }

        Check(dayNight != null && sleep != null && state != null && npc != null && driver != null && client != null, "refs");
        if (dayNight == null || sleep == null || state == null || npc == null || driver == null || client == null)
        {
            Finish(1);
            yield break;
        }

        var buildWorld = typeof(DirectorClient).GetMethod("BuildWorld", BindingFlags.Instance | BindingFlags.NonPublic);
        DirectorClient.WorldDto WorldSnapshot() => buildWorld != null
            ? buildWorld.Invoke(client, new object[] { "bed" }) as DirectorClient.WorldDto
            : null;
        Check(client.state == state && client.dayNight == dayNight, "director_state_wired");

        var player = UnityEngine.Object.FindObjectOfType<PlayerController>();
        var toPlayer = player != null ? player.transform.position - npc.transform.position : Vector3.zero;
        toPlayer.y = 0f;
        var facing = toPlayer.sqrMagnitude > 0.001f ? Vector3.Dot(npc.transform.forward, toPlayer.normalized) : -1f;
        Check(player != null && facing > 0.6f, "npc_faces_player_at_start", facing.ToString("F2"));

        Check(!dayNight.IsMorning && !dayNight.IsTransitioning, "starts_at_night");
        var worldNight = WorldSnapshot();
        Check(worldNight != null && worldNight.light == "on" && worldNight.curtain == "closed" && worldNight.time == "night",
            "world_state_night", worldNight != null ? $"{worldNight.light}/{worldNight.curtain}/{worldNight.time}" : "missing");
        Check(state.roomLights != null && state.roomLights.Length == 1
            && state.roomLights[0] != null && state.roomLights[0].gameObject.name == "BedroomLampLight",
            "bedroom_lamp_reference");
        var curtainStart = state.curtain != null ? state.curtain.localPosition : Vector3.zero;
        Capture("01-night.png");

        yield return Execute(executor, new[]
        {
            new DirectorClient.CommandDto { op = "set", target = "light", state = "off" },
        });
        Check(state.roomLights[0] != null && !state.roomLights[0].enabled, "bedroom_lamp_off");
        Capture("01b-night-light-off.png");

        yield return Execute(executor, new[]
        {
            new DirectorClient.CommandDto { op = "set", target = "light", state = "on" },
        });
        Check(state.roomLights[0] != null && state.roomLights[0].enabled && state.roomLights[0].intensity > 0.1f,
            "bedroom_lamp_on");
        Capture("01c-night-light-on.png");

        yield return Execute(executor, new[]
        {
            new DirectorClient.CommandDto { op = "set", target = "npc", state = "sleep" },
        });
        yield return WaitFor(() => sleep.IsInSleep, 30f);
        Check(sleep.IsInSleep, "sleep_before_morning", driver.CurrentStateName);
        Capture("02-night-sleep.png");

        yield return Execute(executor, new[]
        {
            new DirectorClient.CommandDto { op = "set", target = "time", state = "morning" },
        });
        yield return WaitFor(
            () => dayNight.IsMorning && !dayNight.IsTransitioning && sleep.player.enabled && driver.CurrentStateName == "Idle",
            20f);
        Check(dayNight.IsMorning && !dayNight.IsTransitioning, "morning_complete");
        Check(!sleep.IsActive && sleep.player.enabled, "morning_restores_player");
        Check(driver.CurrentStateName == "Idle", "morning_npc_idle", driver.CurrentStateName);
        Check(state.curtain == null || Vector3.Distance(state.curtain.localPosition, curtainStart) > 0.1f, "morning_opens_curtain");
        Check(dayNight.sun != null && Mathf.Abs(dayNight.sun.intensity - dayNight.morningSunIntensity) < 0.02f,
            "morning_sun", dayNight.sun != null ? dayNight.sun.intensity.ToString("F2") : "missing");
        var worldMorning = WorldSnapshot();
        Check(worldMorning != null && worldMorning.light == "off" && worldMorning.curtain == "open" && worldMorning.time == "morning",
            "world_state_morning", worldMorning != null ? $"{worldMorning.light}/{worldMorning.curtain}/{worldMorning.time}" : "missing");
        Capture("03-morning.png");

        yield return Execute(executor, new[]
        {
            new DirectorClient.CommandDto { op = "set", target = "time", state = "morning" },
        });
        Check(!dayNight.IsTransitioning, "morning_idempotent");

        yield return Execute(executor, new[]
        {
            new DirectorClient.CommandDto { op = "set", target = "time", state = "night" },
        });
        yield return WaitFor(() => !dayNight.IsMorning && !dayNight.IsTransitioning, 10f);
        Check(!dayNight.IsMorning && !dayNight.IsTransitioning, "night_restored");
        Check(dayNight.sun != null && Mathf.Abs(dayNight.sun.intensity - dayNight.nightSunIntensity) < 0.02f,
            "night_sun", dayNight.sun != null ? dayNight.sun.intensity.ToString("F2") : "missing");
        var worldNightRestored = WorldSnapshot();
        Check(worldNightRestored != null && worldNightRestored.light == "on" && worldNightRestored.curtain == "closed" && worldNightRestored.time == "night",
            "world_state_night_restored", worldNightRestored != null ? $"{worldNightRestored.light}/{worldNightRestored.curtain}/{worldNightRestored.time}" : "missing");
        Capture("04-night-restored.png");
        Finish(failures == 0 ? 0 : 1);
    }

    static IEnumerator Execute(CommandExecutor executor, DirectorClient.CommandDto[] commands)
    {
        executor.StartCoroutine(executor.Execute(commands));
        while (executor.IsBusy)
        {
            yield return null;
        }
    }

    static IEnumerator WaitFor(Func<bool> predicate, float timeout)
    {
        var deadline = Time.time + timeout;
        while (!predicate() && Time.time < deadline)
        {
            yield return null;
        }
    }

    static void Capture(string file)
    {
        Directory.CreateDirectory(OutDir);
        var camera = Camera.main;
        var rt = new RenderTexture(1280, 720, 24, RenderTextureFormat.ARGB32) { antiAliasing = 4 };
        var texture = new Texture2D(1280, 720, TextureFormat.RGB24, false);
        camera.targetTexture = rt;
        camera.Render();
        RenderTexture.active = rt;
        texture.ReadPixels(new Rect(0, 0, 1280, 720), 0, 0);
        texture.Apply();
        RenderTexture.active = null;
        camera.targetTexture = null;
        File.WriteAllBytes(Path.Combine(OutDir, file), texture.EncodeToPNG());
        UnityEngine.Object.Destroy(rt);
        UnityEngine.Object.Destroy(texture);
    }

    static void Finish(int exitCode)
    {
        Debug.Log($"[DayNightTest] {(exitCode == 0 ? "PASS" : "FAIL")} finished");
        GameLog.Event("day_night_test", "result", exitCode == 0 ? "pass" : "fail");
        SessionState.SetBool(ArmedKey, false);
        SessionState.SetBool(ArmedKey + ".started", false);
        EditorApplication.update -= Tick;
        EditorApplication.ExitPlaymode();
        EditorApplication.delayCall += () => EditorApplication.Exit(exitCode);
    }
}
