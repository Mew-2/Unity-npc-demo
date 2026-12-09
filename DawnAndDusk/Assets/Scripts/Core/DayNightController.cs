using System.Collections;
using System.Linq;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

public class DayNightController : MonoBehaviour
{
    public StateSwitcher state;
    public SleepController sleep;
    public Light sun;
    public float transitionSeconds = 2f;

    [Header("清晨实时光")]
    public float morningSunIntensity = 0.85f;
    public Color morningSunColor = new Color(1f, 0.88f, 0.70f);
    public Color morningAmbient = new Color(0.72f, 0.80f, 0.90f);
    public float morningAmbientIntensity = 0.80f;
    public float morningSkyExposure = 1.0f;

    [Header("夜间实时光")]
    public float nightSunIntensity = 0.08f;
    public Color nightSunColor = new Color(0.34f, 0.46f, 0.75f);
    public Color nightAmbient = new Color(0.06f, 0.09f, 0.18f);
    public float nightAmbientIntensity = 0.25f;
    public float nightSkyExposure = 0.22f;
    public float morningPostExposure = 0.15f;
    public float nightPostExposure = -1.1f;

    Material _skybox;
    ColorAdjustments _colorAdjustments;
    Coroutine _transition;

    public bool IsMorning { get; private set; }
    public bool IsTransitioning => _transition != null;

    void Awake()
    {
        if (state == null)
        {
            state = FindObjectOfType<StateSwitcher>();
        }
        if (sleep == null)
        {
            sleep = FindObjectOfType<SleepController>();
        }
        if (sun == null)
        {
            sun = FindObjectsOfType<Light>().FirstOrDefault(light => light.type == LightType.Directional);
        }
        if (sun == null)
        {
            var go = new GameObject("DayNightSun");
            sun = go.AddComponent<Light>();
            sun.type = LightType.Directional;
        }
        if (RenderSettings.skybox != null)
        {
            _skybox = new Material(RenderSettings.skybox);
            RenderSettings.skybox = _skybox;
        }
        RenderSettings.ambientMode = AmbientMode.Flat;

        var volumeGo = new GameObject("DayNightVolume");
        volumeGo.transform.SetParent(transform, false);
        var volume = volumeGo.AddComponent<Volume>();
        volume.isGlobal = true;
        volume.priority = 10f;
        volume.profile = ScriptableObject.CreateInstance<VolumeProfile>();
        _colorAdjustments = volume.profile.Add<ColorAdjustments>(true);
        _colorAdjustments.postExposure.overrideState = true;
        _colorAdjustments.colorFilter.overrideState = true;
        _colorAdjustments.saturation.overrideState = true;
    }

    void Start()
    {
        if (state != null)
        {
            state.SetCurtain(false);
            state.SetLight(true, 0.45f);
        }
        Apply(false, 1f);
    }

    public void SetMorning()
    {
        SetTime(true);
    }

    public void SetNight()
    {
        SetTime(false);
    }

    void SetTime(bool morning)
    {
        if (IsMorning == morning)
        {
            return;
        }
        if (_transition != null)
        {
            StopCoroutine(_transition);
        }

        _transition = StartCoroutine(Transition(morning));
    }

    IEnumerator Transition(bool morning)
    {
        IsMorning = morning;
        GameLog.Event("day_night", "phase", "begin", "target", morning ? "morning" : "night");
        if (state != null)
        {
            state.SetCurtain(morning);
            state.SetLight(!morning, morning ? 1f : 0.45f);
        }

        var elapsed = 0f;
        while (elapsed < transitionSeconds)
        {
            elapsed += Time.deltaTime;
            Apply(morning, Mathf.SmoothStep(0f, 1f, elapsed / transitionSeconds));
            yield return null;
        }

        Apply(morning, 1f);
        _transition = null;
        GameLog.Event("day_night", "phase", "complete", "target", morning ? "morning" : "night");
        if (morning && sleep != null && sleep.IsActive)
        {
            sleep.Exit();
        }
    }

    void Apply(bool morning, float t)
    {
        if (sun != null)
        {
            sun.enabled = true;
            sun.intensity = Mathf.Lerp(sun.intensity, morning ? morningSunIntensity : nightSunIntensity, t);
            sun.color = Color.Lerp(sun.color, morning ? morningSunColor : nightSunColor, t);
        }

        RenderSettings.ambientLight = Color.Lerp(
            RenderSettings.ambientLight,
            morning ? morningAmbient : nightAmbient,
            t);
        RenderSettings.ambientIntensity = Mathf.Lerp(
            RenderSettings.ambientIntensity,
            morning ? morningAmbientIntensity : nightAmbientIntensity,
            t);

        if (_skybox != null && _skybox.HasProperty("_Exposure"))
        {
            _skybox.SetFloat("_Exposure", Mathf.Lerp(
                _skybox.GetFloat("_Exposure"),
                morning ? morningSkyExposure : nightSkyExposure,
                t));
        }

        if (_colorAdjustments != null)
        {
            _colorAdjustments.postExposure.value = Mathf.Lerp(
                _colorAdjustments.postExposure.value,
                morning ? morningPostExposure : nightPostExposure,
                t);
            _colorAdjustments.colorFilter.value = Color.Lerp(
                _colorAdjustments.colorFilter.value,
                morning ? Color.white : new Color(0.72f, 0.82f, 1f),
                t);
            _colorAdjustments.saturation.value = Mathf.Lerp(
                _colorAdjustments.saturation.value,
                morning ? 0f : -12f,
                t);
        }
    }
}
