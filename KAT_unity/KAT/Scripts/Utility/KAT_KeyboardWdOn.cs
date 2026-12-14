/*
In-game keyboard with Write Defaults ON.

The keyboard's typing needs nothing special with WD on: its states only set animator parameters through parameter drivers (drivers ignore write defaults), and
the text itself is stored by the WD-on persistence layers in KAT_WdOn.cs, which already have the alternate (one slot at a time) pointer states the keyboard uses.

What does not survive WD on is the main keyboard layer (KAT_Keyboard). With WD off its states can be "empty": StandBy holds the Enable clip (keyboard object on),
and every typing state just uses KAT_Nothing, which leaves the keyboard object exactly as StandBy set it. With WD on, a state writes the DEFAULT value of every
property the layer animates anywhere, as soon as it does not animate that property itself. The defaults are the keyboard's state when the avatar was installed
(object off, constraints on). So the keyboard would switch itself off, and snap its constraints back, for as long as a key, Space, Clear, Backspace, the Fix Pointer
state or a wide glyph's follow-up state was active. Typing looked dead, and the keyboard flickered.

The other keyboard layers do not have the problem: Shift, Proximity, Highlight and Legend have a clip with the full set of properties in every state, the key
scan layer uses the same clip everywhere, and the page layer animates nothing.

This gives every state of the main layer a clip with the complete set of properties the layer animates, holding the value that state means:
  Disabled           the Disable clip
  Init, Init Active  the Init clip
  StandBy, Active    the Enable clip
  every other state  the Enable values, held for the same one second as KAT_Nothing (some of these states leave by exit time, which is a fraction of the
                     clip's length, so the length has to stay 1 s)
Under WD off nothing here is used, and the layer is built exactly as before.
*/

#if UNITY_EDITOR

using System.Collections.Generic;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;

using KillFrenzy.AvatarTextTools.Settings;

namespace KillFrenzy.AvatarTextTools.Utility
{
	public static class KatKeyboardWdOn
	{
		private const float HoldLength = 1f;   // KAT_Nothing is one second long

		// Call after the keyboard layers have been added and before write defaults are forced on for the KAT layers.
		public static bool Apply(AnimatorController controller, KatSettings settings, KatAnimations animations)
		{
			if (controller == null || settings == null || animations == null) return false;
			if (!settings.InstallKeyboard || !settings.UseWriteDefaultsOn) return true;
			if (animations.keyboardDisable == null || animations.keyboardInit == null || animations.keyboardEnable == null || animations.nothing == null) {
				Debug.LogError("KAT WD-On keyboard: the keyboard clips could not be loaded.");
				return false;
			}

			AnimatorControllerLayer main = null;
			foreach (AnimatorControllerLayer layer in controller.layers) {
				if (layer.name == settings.ParamKeyboardPrefix) { main = layer; break; }
			}
			if (main == null) {
				Debug.LogError("KAT WD-On keyboard: the main keyboard layer '" + settings.ParamKeyboardPrefix + "' was not found.");
				return false;
			}

			AnimationClip disable = Copy(settings, "KeyboardWdDisable", animations.keyboardDisable, 0f);
			AnimationClip init = Copy(settings, "KeyboardWdInit", animations.keyboardInit, 0f);
			AnimationClip enable = Copy(settings, "KeyboardWdEnable", animations.keyboardEnable, 0f);
			AnimationClip hold = Copy(settings, "KeyboardWdHold", animations.keyboardEnable, HoldLength);
			AssetDatabase.SaveAssets();

			int replaced = 0, kept = 0;
			foreach (AnimatorState state in AllStates(main.stateMachine)) {
				AnimationClip clip = state.motion as AnimationClip;
				if (clip == animations.keyboardDisable) { state.motion = disable; replaced++; }
				else if (clip == animations.keyboardInit) { state.motion = init; replaced++; }
				else if (clip == animations.keyboardEnable) { state.motion = enable; replaced++; }
				else if (clip == animations.nothing || state.motion == null) { state.motion = hold; replaced++; }
				else kept++;
			}
			EditorUtility.SetDirty(controller);
			Debug.Log("KAT WD-On keyboard: " + replaced + " state(s) of '" + main.name + "' now hold the keyboard's own values" +
				(kept > 0 ? " (" + kept + " left alone)." : "."));
			return true;
		}

		// A copy of `source` with every curve kept. stretchTo > 0 flattens each curve to its first value and makes the clip that long.
		private static AnimationClip Copy(KatSettings settings, string name, AnimationClip source, float stretchTo)
		{
			AnimationClip clip = KatPagedClips.LoadOrCreateClip(settings, name);
			foreach (EditorCurveBinding binding in AnimationUtility.GetCurveBindings(source)) {
				AnimationCurve curve = AnimationUtility.GetEditorCurve(source, binding);
				if (curve == null) continue;
				if (stretchTo > 0f) curve = AnimationCurve.Constant(0f, stretchTo, curve.Evaluate(0f));
				AnimationUtility.SetEditorCurve(clip, binding, curve);
			}
			EditorUtility.SetDirty(clip);
			return clip;
		}

		private static IEnumerable<AnimatorState> AllStates(AnimatorStateMachine machine)
		{
			if (machine == null) yield break;
			foreach (ChildAnimatorState child in machine.states) yield return child.state;
			foreach (ChildAnimatorStateMachine sub in machine.stateMachines) {
				foreach (AnimatorState state in AllStates(sub.stateMachine)) yield return state;
			}
		}
	}
}

#endif
