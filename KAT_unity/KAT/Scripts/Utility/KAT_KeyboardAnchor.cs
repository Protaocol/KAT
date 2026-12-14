/*
Where the keyboard stays once it has been placed: frozen in the world, or fixed relative to the avatar.

The keyboard prefab already has the two switches for this. KillFrenzyAvatarKeyboard/ConstraintWorld is a constraint that freezes everything under it in
world space while it is enabled; with it disabled that object is just a child of the avatar and goes wherever the avatar goes. The keyboard layer's clips always
enable it (so the keyboard stays where it was put). This adds one tiny layer, driven by the local KAT_Keyboard_Follow bool in the Advanced menu, whose two states
write only that one property:

  KAT_Keyboard_Follow off  ConstraintWorld enabled   -> the keyboard stays in the world
  KAT_Keyboard_Follow on   ConstraintWorld disabled  -> the keyboard stays where it is relative to the avatar and moves with it

The layer comes after the keyboard layers so it wins, and both of its states have a clip, so it behaves the same with WD on or off.
*/

#if UNITY_EDITOR

using UnityEditor;
using UnityEngine;
using UnityEngine.Animations;

using KillFrenzy.AvatarTextTools.Settings;

namespace KillFrenzy.AvatarTextTools.Utility
{
	public static class KatKeyboardAnchor
	{
		private const string WorldConstraintPath = "KillFrenzyAvatarKeyboard/ConstraintWorld";

		public static void GetClips(KatSettings settings, out AnimationClip world, out AnimationClip follow)
		{
			world = Make(settings, "KeyboardAnchorWorld", 1f);
			follow = Make(settings, "KeyboardAnchorFollow", 0f);
			AssetDatabase.SaveAssets();
		}

		private static AnimationClip Make(KatSettings settings, string name, float enabled)
		{
			AnimationClip clip = KatPagedClips.LoadOrCreateClip(settings, name);
			EditorCurveBinding binding = new EditorCurveBinding();
			binding.path = WorldConstraintPath;
			binding.type = typeof(ParentConstraint);
			binding.propertyName = "m_Enabled";
			AnimationUtility.SetEditorCurve(clip, binding, new AnimationCurve(new Keyframe(0f, enabled), new Keyframe(1f / 60f, enabled)));
			EditorUtility.SetDirty(clip);
			return clip;
		}
	}
}

#endif
