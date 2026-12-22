# A window's buttons, menus and boxes by name, and pressing them, for hands.py: JSON lines in,
# JSON lines out. Windows' own accessibility interface (UI Automation); no mouse and no keys.
# .NET's older wrapper of it read everything but couldn't press a plain button in a window
# that isn't in front, so this is the COM one, described by the type library inside Windows.
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false
$dir = Join-Path $env:LOCALAPPDATA 'Temp\buddy-hands'
$ver = (Get-Item "$env:WINDIR\System32\UIAutomationCore.dll").VersionInfo.FileVersionRaw
$dll = Join-Path $dir "UIAutomationClient-$ver.dll"
if (-not (Test-Path $dll)) {
  New-Item -ItemType Directory -Force $dir | Out-Null
  Add-Type -TypeDefinition @'
using System; using System.Reflection; using System.Reflection.Emit; using System.Runtime.InteropServices;
public class Tlb : ITypeLibImporterNotifySink {
  [DllImport("oleaut32.dll", CharSet = CharSet.Unicode, PreserveSig = false)]
  static extern void LoadTypeLibEx(string f, int k, [MarshalAs(UnmanagedType.Interface)] out object lib);
  public void ReportEvent(ImporterEventKind k, int c, string m) { }
  public Assembly ResolveRef(object l) { return null; }
  public static void Make(string from, string dir, string file) {
    object lib; LoadTypeLibEx(from, 2, out lib);
    Environment.CurrentDirectory = dir;
    new TypeLibConverter().ConvertTypeLibToAssembly(lib, file, 0, new Tlb(), null, null, "UIAutomationClient", null).Save(file);
  }
}
'@
  [Tlb]::Make("$env:WINDIR\System32\UIAutomationCore.dll", $dir, (Split-Path $dll -Leaf))
}
Add-Type -Path $dll
Add-Type -ReferencedAssemblies $dll, System.Web.Extensions -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Threading;
using System.Web.Script.Serialization;
using UIAutomationClient;

public static class Hands {
  static IUIAutomation uia;
  static readonly List<IUIAutomationElement> last = new List<IUIAutomationElement>();
  static readonly Dictionary<int, string> kinds = new Dictionary<int, string> {
    {50000, "button"}, {50031, "button"}, {50002, "checkbox"}, {50013, "option"}, {50011, "menu item"}, {50019, "tab"},
    {50007, "item"}, {50024, "item"}, {50003, "dropdown"}, {50004, "box"}, {50030, "text box"}, {50005, "link"},
    {50015, "slider"}, {50020, ""}
  };
  const int NAME = 30005, KIND = 30003, ENABLED = 30010, ID = 30011, PASSWORD = 30019, OFFSCREEN = 30022,
            HAS_TOGGLE = 30041, TOGGLED = 30086, HAS_SELECT = 30036, SELECTED = 30079, HAS_VALUE = 30043, VALUE = 30045,
            HAS_RANGE = 30033, HAS_EXPAND = 30028, RANGE = 30047, MOST = 30050;

  [DllImport("user32.dll")] static extern IntPtr GetWindow(IntPtr h, uint how);
  [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
  [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
  [DllImport("user32.dll")] static extern bool IsWindowEnabled(IntPtr h);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetClassNameW(IntPtr h, System.Text.StringBuilder b, int n);
  delegate bool Each(IntPtr h, IntPtr p);
  [DllImport("user32.dll")] static extern bool EnumWindows(Each f, IntPtr p);
  static string Class(IntPtr h) { var b = new System.Text.StringBuilder(200); GetClassNameW(h, b, 200); return b.ToString(); }
  static uint Pid(IntPtr h) { uint p; GetWindowThreadProcessId(h, out p); return p; }

  // The window, after its open menus and dialogs, which are windows of their own.
  static List<IntPtr> Windows(IntPtr main) {
    var all = new List<IntPtr>(); uint pid = Pid(main);
    EnumWindows((h, p) => {
      if (h != main && IsWindowVisible(h) && Pid(h) == pid) {
        bool owned = false;
        for (var o = GetWindow(h, 4); o != IntPtr.Zero; o = GetWindow(o, 4)) owned |= o == main;
        if (owned || Class(h) == "#32768") all.Add(h);
      }
      return true; }, IntPtr.Zero);
    if (all.Count == 0 || IsWindowEnabled(main)) all.Add(main);      // behind a dialog it doesn't answer, nor could you use it
    return all;
  }

  static string Cut(string s, int n) { return s.Length > n ? s.Substring(0, n) + "..." : s; }
  static bool Yes(object o) { return o is bool && (bool)o; }

  static object Look(long h) {
    last.Clear();
    var controls = new List<object>(); var texts = new List<string>(); var seen = new HashSet<string>(); var menu = new HashSet<string>();
    IUIAutomationCondition any = null;
    foreach (var k in kinds.Keys) {
      var c = uia.CreatePropertyCondition(KIND, k);
      any = any == null ? c : uia.CreateOrCondition(any, c);
    }
    var cond = uia.CreateAndCondition(any, uia.CreatePropertyCondition(ENABLED, true));
    var cache = uia.CreateCacheRequest();
    foreach (int p in new[] { NAME, KIND, ID, PASSWORD, OFFSCREEN, HAS_TOGGLE, TOGGLED, HAS_SELECT, SELECTED, HAS_VALUE, VALUE,
                              HAS_RANGE, HAS_EXPAND, RANGE, MOST }) cache.AddProperty(p);
    foreach (var w in Windows(new IntPtr(h))) {
      IUIAutomationElementArray found;
      try { found = uia.ElementFromHandle(w).FindAllBuildCache(TreeScope.TreeScope_Descendants, cond, cache); }
      catch (COMException) { if (w == new IntPtr(h)) throw; continue; }       // a menu that has just closed
      for (int i = 0; i < found.Length && controls.Count < 150; i++) {
        var e = found.GetElement(i);
        Func<int, object> get = e.GetCachedPropertyValue;
        string name = (get(NAME) as string ?? "").Trim(), kind = kinds[(int)get(KIND)];
        if (Yes(get(PASSWORD)) || Yes(get(OFFSCREEN))) continue;
        if (kind == "") { if (name != "" && texts.Count < 60 && seen.Add(name)) texts.Add(Cut(name, 200)); continue; }
        bool box = kind == "box" || kind == "text box";
        if (name == "") name = box ? "text" : get(ID) as string ?? "";
        if (name == "") continue;
        if (kind == "menu item" && !menu.Add(name + "|" + get(ID))) continue;     // Notepad's open menu is in there twice
        object on = null; string value = null;
        if (Yes(get(HAS_TOGGLE))) on = Convert.ToInt32(get(TOGGLED)) == 1;
        else if (Yes(get(HAS_SELECT))) on = Yes(get(SELECTED));
        if (Yes(get(HAS_VALUE)) && (box || kind == "dropdown")) value = Cut(get(VALUE) as string ?? "", 200);
        if (Yes(get(HAS_RANGE))) value = get(RANGE) + " of " + get(MOST);
        last.Add(e);
        controls.Add(new { id = last.Count - 1, kind, name = Cut(name, 100), on, value, code = get(ID) as string ?? "",
                           opens = Yes(get(HAS_EXPAND)) && !Yes(get(HAS_TOGGLE)) });
      }
    }
    return new { controls, texts, error = "" };
  }

  static string Press(IUIAutomationElement e) {
    if (e.CurrentIsEnabled == 0) return "it's greyed out";
    object p;
    if ((p = e.GetCurrentPattern(10010)) != null) { ((IUIAutomationSelectionItemPattern)p).Select(); return ""; }
    if ((p = e.GetCurrentPattern(10015)) != null) { ((IUIAutomationTogglePattern)p).Toggle(); return ""; }
    if ((p = e.GetCurrentPattern(10000)) != null) { ((IUIAutomationInvokePattern)p).Invoke(); return ""; }
    if ((p = e.GetCurrentPattern(10005)) != null) {
      var x = (IUIAutomationExpandCollapsePattern)p;
      if (x.CurrentExpandCollapseState == ExpandCollapseState.ExpandCollapseState_Expanded) x.Collapse(); else x.Expand();
      return "";
    }
    return "it can't be pressed";
  }

  static string Put(IUIAutomationElement e, string text) {
    if (e.CurrentIsPassword != 0) return "never into a password box";
    object p; double d;
    if ((p = e.GetCurrentPattern(10002)) != null && ((IUIAutomationValuePattern)p).CurrentIsReadOnly == 0) { ((IUIAutomationValuePattern)p).SetValue(text); return ""; }
    if ((p = e.GetCurrentPattern(10003)) != null && double.TryParse(text, out d)) { ((IUIAutomationRangeValuePattern)p).SetValue(d); return ""; }
    return "it can't be filled in";
  }

  // A press that opens a dialog may not come back until the dialog is gone: not waited for.
  static string Soon(Func<string> f) {
    string r = "";
    var t = new Thread(() => { try { r = f(); } catch (Exception x) { r = x.Message; } });
    t.IsBackground = true; t.SetApartmentState(ApartmentState.MTA); t.Start(); t.Join(1500);
    return r;
  }

  static void Work() {
    uia = new CUIAutomation();
    var js = new JavaScriptSerializer { MaxJsonLength = 20000000 };
    Console.WriteLine("{\"ready\":true}"); string line;
    while ((line = Console.In.ReadLine()) != null) {
      object o = null;
      try {
        var q = js.Deserialize<Dictionary<string, object>>(line);
        if ((string)q["op"] == "look") {
          for (int i = 0; o == null; i++) try { o = Look(Convert.ToInt64(q["h"])); } catch (COMException) { if (i > 3) throw; Thread.Sleep(200); }
        } else {
          var e = last[Convert.ToInt32(q["id"])];
          o = new { error = (string)q["op"] == "press" ? Soon(() => Press(e)) : Soon(() => Put(e, (string)q["text"])) };
        }
      } catch (Exception x) { o = new { controls = new object[0], texts = new string[0], error = x.Message }; }
      Console.WriteLine(js.Serialize(o));
    }
  }
  public static void Loop() { var t = new Thread(Work); t.SetApartmentState(ApartmentState.MTA); t.Start(); t.Join(); }
}
'@
[Hands]::Loop()
