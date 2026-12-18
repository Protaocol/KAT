/*
Copyright 2023 KillFrenzy / Evan Tran

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the “Software”), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED “AS IS”, WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY,
WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN
CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
*/

#if UNITY_EDITOR

using UnityEngine;

namespace KillFrenzy.AvatarTextTools.Settings
{
	public class KatSettings
	{
		public readonly int SDK = KatSDK.VRChat;
		public readonly string ParamTextVisible = "KAT_Visible";
		public readonly string ParamTextPointer = "KAT_Pointer";
		public readonly string ParamTextSyncPrefix = "KAT_CharSync";
		public readonly string ParamTextPageSyncPrefix = "KAT_PageSync";
		public readonly string ParamTextWdOnMemoryCharPrefix = "KAT_WDOnCharMem";
		public readonly string ParamTextWdOnMemoryPagePrefix = "KAT_WDOnPageMem";
		public readonly string ParamTextWdOnAlwaysOne = "KAT_WDOnAlwaysOne";

		public readonly string ParamHeadAnchor = "KAT_HeadAnchor";
		public readonly string ParamSpeed = "KAT_Speed";
		public readonly string ParamStyle = "KAT_Style";

		// Advanced submenu inside "KAT Text" (local-only, one animator layer each).
		public readonly string ParamAdvPrefix = "KAT_Adv_";
		public readonly string ParamAdvBillboard = "KAT_Adv_Billboard";   // Int: 0 = auto (the head anchor decides), 1 = always face the viewer, 2 = never
		public readonly string ParamAdvGrow = "KAT_Adv_Grow";             // Bool, default on:  _GrowEnabled
		public readonly string ParamAdvBox = "KAT_Adv_Box";               // Bool, default on:  _BoxEnabled
		public readonly string ParamAdvShrink = "KAT_Adv_Shrink";         // Bool, default on:  _ShrinkToFit
		public readonly string ParamAdvBold = "KAT_Adv_Bold";             // Bool, default off: _Weight
		public readonly string ParamAdvSize = "KAT_Adv_Size";             // Float radial, 0.5 = normal size. Scales the whole board
		public const float AdvSizeMin = 0.35f;                           // radial 0.0
		public const float AdvSizeDefault = 1.0f;                        // radial 0.5
		public const float AdvSizeMax = 2.5f;                            // radial 1.0

		// Board controls (hold/drop/follow). One synced int, built by KAT_Board.cs.
		public readonly string ParamBoardPrefix = "KAT_Board_";
		public readonly string ParamBoardMode = "KAT_Board_Mode";         // Int, synced: 0 dock, 1 hold left, 2 hold right, 3 drop in world, 4 drop and follow
		public const int BoardModeDock = 0, BoardModeHoldLeft = 1, BoardModeHoldRight = 2, BoardModeWorld = 3, BoardModeFollow = 4;
		public readonly string BoardHandLeftName = "KAT_Board_HandL";
		public readonly string BoardHandRightName = "KAT_Board_HandR";
		public readonly string BoardFollowName = "KAT_Board_Follow";
		// Lives under KillFrenzyAvatarText so removing KAT cleans up the targets too.
		public readonly string BoardTargetsName = "KAT_Board_Targets";
		// Hand target = point under hand bone + anchor pulled to it, keeping root facing (no wrist twist).
		public readonly string BoardHandLeftPointName = "KAT_Board_HandL_Point";
		public readonly string BoardHandRightPointName = "KAT_Board_HandR_Point";
		public readonly string HeadAttachmentPointName = "KAT_Head_AttachmentPoint";
		public readonly string HeadTopPivotName = "KAT_Head_Top_Pivot";
		public readonly Vector3 HeadAnchorOffset = new Vector3(-0.4f, 0.15f, 0.15f);
		public readonly Vector3 RightHeadAnchorOffset = new Vector3(0.4f, 0.15f, 0.15f);
		public readonly Vector3 TopHeadAnchorOffset = new Vector3(0.0f, 0.45f, 0.15f);
		public readonly Vector3 ChestAnchorOffset = new Vector3(0.0f, 0.0f, 0.2f);
		public const int ConstraintSourceChest = 0;
		public const int ConstraintSourceHeadLeft = 1;
		public const int ConstraintSourceHeadRight = 2;
		public const int ConstraintSourceHeadTop = 3;

		public readonly string ParamKeyboardPrefix = "KAT_Keyboard";
		// Keyboard follow mode (local, saved): false = world-frozen, true = follows avatar.
		public readonly string ParamKeyboardFollow = "KAT_Keyboard_Follow";
		public readonly string ParamKeyboardPressed = "KAT_KeyboardPressed";
		public readonly string ParamKeyboardShift = "KAT_KeyboardShift";
		public readonly string ParamKeyboardProximity = "KAT_KeyboardProximity";
		public readonly string ParamKeyboardProximityExit = "KAT_KeyboardProximityExit";
		public readonly string ParamKeyboardHighlight = "KAT_KeyboardHighlight";
		public readonly string ParamKeyboardPressedClear = "KAT_KeyboardPressedClear";
		public readonly string ParamKeyboardPressedBackspace = "KAT_KeyboardPressedBksp";
		public readonly string ParamKeyboardPressedShiftL = "KAT_KeyboardPressedShiftL";
		public readonly string ParamKeyboardPressedShiftR = "KAT_KeyboardPressedShiftR";

		public readonly string ParamKeyboardPressedSpace = "KAT_KeyboardPressedSpace";
		public readonly string ParamKeyboardPressedPageUp = "KAT_KeyboardPressedPgUp";
		public readonly string ParamKeyboardPressedPageDown = "KAT_KeyboardPressedPgDn";

		// Local helper parameters of the keyboard. None of them is synced.
		// Local key-scan params written by a Direct blend tree over KAT_KeyboardPressed{n}.
		// KeyDown = pressed count, KeyCode = active slot (0..127).
		// KeyHighlight = what KAT_KeyboardHighlight should show for it.
		public readonly string ParamKeyboardKeyDown = "KAT_KeyboardKeyDown";
		public readonly string ParamKeyboardKeyCode = "KAT_KeyboardKeyCode";
		public readonly string ParamKeyboardKeyHighlight = "KAT_KeyboardKeyHl";
		public readonly string ParamKeyboardMode = "KAT_KeyboardMode";             // int: 0 = page 0 (narrow), 1 = wide page slots 0..127, 2 = wide page slots 128..254
		public readonly string ParamKeyboardOdd = "KAT_KeyboardOdd";               // bool: the next slot to write is odd (wide glyphs must start on an even one)
		public readonly string ParamKeyboardLastWide = "KAT_KeyboardLastWide";     // bool: the last thing typed was a wide glyph, so Backspace removes two slots
		public readonly string ParamKeyboardPageValue = "KAT_KeyboardPageValue";   // float: what to write into the page cell for the lead half of a wide glyph
		public readonly string ParamKeyboardPageNorm = "KAT_KeyboardPageNorm";     // float: keyboard page / last keyboard page, drives the live key legends
		public readonly string KeyboardLayoutPath = "KillFrenzyAvatarKeyboard/ConstraintWorld/ConstraintChild/Keyboard/Layout";

		// Highlight IDs (glyph keys are 0..63). Keep in sync with tools/gen_keyboard.py.
		public readonly int KeyboardKeyClear = 64;
		public readonly int KeyboardKeyBackspace = 65;
		public readonly int KeyboardKeyShiftL = 66;
		public readonly int KeyboardKeyShiftR = 67;
		public readonly int KeyboardKeySpace = 68;
		public readonly int KeyboardKeyPageUp = 69;
		public readonly int KeyboardKeyPageDown = 70;

		// Keyboard types one 128-slot half-page at a time: 64..127 normally, 0..63 with Shift.
		// Slot 253 = Backspace hold/skip (was 97, which collided with a glyph). 254 = FOLLOW marker.
		public const int KeyboardHoldSlot = 253;
		public const int KeyboardFollowSlot = 254;
		public const int KeyboardPageHoldSymbol = 254;      // page channels: no real page or page pair has this value (format 2 tops out at 224, format 3 at 253)
		public readonly float KeyboardBackspaceMode = (KeyboardHoldSlot - 255f) / 127f;
		public readonly float KeyboardPageHold = (KeyboardPageHoldSymbol - 255f) / 127f;

		// Two 64-receiver sets share the 64 physical keys (KAT_KeyboardPressed{n} = slot n).
		public readonly int KeyboardKeysCount = 128;

		public readonly string CharacterAnimationFolder = "KAT_CharAnimations/";
		public readonly string CharacterAnimationClipNamePrefix = "Char";
		public readonly int TextLength = 128;
		public const int SyncParamsMin = 2;
		public const int SyncParamsMax = 16;
		public const int SyncParamsDefault = 4;
		public const int PageFormat2 = 2;
		public const int PageFormat3 = 3;
		public const int MaxPage2 = 14;
		public const int MaxPage3 = 253;
		public const string PageFormat3Keyword = "KAT_PAGE_FORMAT_3";
		public readonly int SyncParamsSize;
		public readonly int PageFormat = PageFormat2;
		public readonly int PointerCount;
		public readonly int SlotCount;
		// Always installed now; kept for compat.
		public readonly bool InstallStyleSpeedControls = true;
		public readonly bool InstallAdvancedMenu;
		public readonly bool InstallBoardControls;   // VRChat only, and it needs VRC constraints (SDK 3.5+)
		public readonly int PointerAltSyncOffset = 100;
		public readonly bool InstallKeyboard = true;
		public readonly bool UseWriteDefaultsOn;
		public readonly KatConfig Config;

		public readonly string GeneratedOutputFolderName = "KAT_GeneratedOutput";

		public readonly string TextAttachmentPointName = "KAT_Text_AttachmentPoint";
		public readonly string KeyboardAttachmentPointName = "KAT_Keyboard_AttachmentPoint";
		public readonly int AttachmentPoint = KatAttachmentPoint.Chest;

		public KatSettings(int sdk = KatSDK.VRChat, bool installKeyboard = true, int attachmentPoint = KatAttachmentPoint.Chest, int syncParamsSize = 4,
			Vector3? headAnchorOffset = null, Vector3? chestAnchorOffset = null, bool useWriteDefaultsOn = false, int slotCount = 128, bool installAdvancedMenu = false, bool installBoardControls = false, KatConfig config = null, int pageFormat = PageFormat2)
		{
			SDK = sdk;
			if (pageFormat != PageFormat2 && pageFormat != PageFormat3)
				throw new System.ArgumentOutOfRangeException(nameof(pageFormat), pageFormat, "pageFormat must be 2 (default, packed pairs) or 3 (one page per synced float).");
			PageFormat = pageFormat;
			InstallKeyboard = installKeyboard;
			int normalizedSyncParams = System.Math.Max(SyncParamsMin, System.Math.Min(SyncParamsMax, syncParamsSize));
			if ((normalizedSyncParams & 1) != 0) normalizedSyncParams++;
			if (TextLength % normalizedSyncParams != 0)
				throw new System.ArgumentOutOfRangeException(nameof(syncParamsSize), syncParamsSize,
					"The installer supports only sync sizes that divide the 128 character slots exactly: 2, 4, 8 or 16");
			SyncParamsSize = normalizedSyncParams;
			UseWriteDefaultsOn = useWriteDefaultsOn;
			PointerCount = (TextLength + SyncParamsSize - 1) / SyncParamsSize;
			int slots = System.Math.Max(SyncParamsSize, System.Math.Min(TextLength, slotCount));
			SlotCount = slots - (slots % SyncParamsSize);
			InstallAdvancedMenu = installAdvancedMenu;
			InstallBoardControls = installBoardControls && sdk == KatSDK.VRChat;
			AttachmentPoint = attachmentPoint;
			Config = config;
			if (config != null) {
				if (config.HeadAnchorOffset.HasValue) HeadAnchorOffset = config.HeadAnchorOffset.Value;
				if (config.ChestAnchorOffset.HasValue) ChestAnchorOffset = config.ChestAnchorOffset.Value;
				if (config.RightHeadAnchorOffset.HasValue) RightHeadAnchorOffset = config.RightHeadAnchorOffset.Value;
				if (config.TopHeadAnchorOffset.HasValue) TopHeadAnchorOffset = config.TopHeadAnchorOffset.Value;
			}
			if (headAnchorOffset.HasValue) HeadAnchorOffset = headAnchorOffset.Value;
			if (chestAnchorOffset.HasValue) ChestAnchorOffset = chestAnchorOffset.Value;
		}

		public int GetPointerCount()
		{
			return (TextLength + SyncParamsSize - 1) / SyncParamsSize;
		}

		public int GetGroupCount()
		{
			return SlotCount / SyncParamsSize;
		}

		public int GetPageSyncCount()
		{
			return PageFormat == PageFormat3 ? SyncParamsSize : SyncParamsSize / 2;
		}

		public int GetPageCellCount(int slots)
		{
			return PageFormat == PageFormat3 ? slots : slots / 2;
		}

		public int GetMaxPage()
		{
			return PageFormat == PageFormat3 ? MaxPage3 : MaxPage2;
		}
	}

	public static class KatAttachmentPoint
	{
		public const int None = 0;
		public const int Head = 1;
		public const int Chest = 2;
	}

	public static class KatSDK
	{
		public const int VRChat = 0;
		public const int ChilloutVR = 1;
	}
}

#endif
