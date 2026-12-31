// 모드와 하모니를 다투지 않는 BepInEx core 를 만든다(2026-12-24, 모드 호환성).
//
// 까닭: 게임은 Lib.Harmony 2.4.2 를 0Harmony.dll 로 싣고, 창작마당 모드와 게임의 모드 안전장치가 그 판을 쓴다.
//       BepInEx 는 같은 이름(0Harmony)의 HarmonyX(원래 2.9, 우리 20261210~20261212_02 배포는 2.10.2)를 먼저 올려, 게임과 모드가 모두 HarmonyX 에 물린다.
//       2.4 에서 새로 생긴 자리를 쓰는 모드는 MissingMethodException·MissingFieldException 으로 멈춘다. 실측(빌드 27617545, 창작마당 모드 106개, 2026-12-24):
//       라이브 20261212_02 에서 순정에서는 되는 모드 10개가 멈췄고(둘은 시작할 때, 여덟은 저장을 불러올 때), 이 로더로 바꾸면 0개다.
// 하는 일(공용 원본 shared/vendor 는 그대로 두고 새 폴더에 쓴다):
//   1. HarmonyX 의 어셈블리 이름을 HPS.HarmonyX 로 바꾸고 BepInEx core 의 참조를 함께 바꾼다 → 0Harmony 는 게임 것 하나만 남는다.
//   2. HarmonyInteropFix(모드 DLL 을 읽는 Assembly.LoadFile/LoadFrom 가로채기·옛 하모니용 DLL 고쳐 쓰기)를 끈다.
//   3. HarmonyX 의 StackTraceFixes(StackFrame.GetMethod·Assembly.GetExecutingAssembly 전역 후킹)를 끈다 — 게임이 어느 모드가 불렀는지 가리는 데 쓰는 함수다.
using System;using System.Collections.Generic;using System.IO;using System.Linq;using System.Security.Cryptography;using System.Text.Json;using Mono.Cecil;using Mono.Cecil.Cil;
static class CorePatch{
 const string Old="0Harmony",New="HPS.HarmonyX";
 static string Sha(byte[] b)=>Convert.ToHexString(SHA256.HashData(b)).ToLowerInvariant();
 static void Empty(ModuleDefinition m,string type,string method){
  var t=m.GetType(type)??throw new Exception("형식 없음: "+type);var d=t.Methods.Single(x=>x.Name==method&&x.HasBody);
  if(d.ReturnType.FullName!="System.Void")throw new Exception("void 가 아님: "+method);
  d.Body.Instructions.Clear();d.Body.ExceptionHandlers.Clear();d.Body.Variables.Clear();d.Body.GetILProcessor().Append(Instruction.Create(OpCodes.Ret));}
 static int Main(string[] a){
  if(a.Length!=2){Console.Error.WriteLine("CorePatch <원본 BepInEx/core> <새 폴더>");return 2;}
  string src=Path.GetFullPath(a[0]),dst=Path.GetFullPath(a[1]);if(src.Equals(dst,StringComparison.OrdinalIgnoreCase))throw new Exception("원본 폴더에는 쓰지 않는다");Directory.CreateDirectory(dst);
  if(Directory.EnumerateFileSystemEntries(dst).Any())throw new Exception("새 폴더가 비어 있지 않다: "+dst);
  var log=new List<object>();
  foreach(var f in Directory.GetFiles(src,"*.dll").OrderBy(x=>x,StringComparer.Ordinal)){
   var bytes=File.ReadAllBytes(f);var name=Path.GetFileName(f);var changes=new List<string>();byte[] result=bytes;string outName=name;
   using(var r=new DefaultAssemblyResolver()){r.AddSearchDirectory(src);
    using var asm=AssemblyDefinition.ReadAssembly(new MemoryStream(bytes),new ReaderParameters{AssemblyResolver=r});var m=asm.MainModule;
    foreach(var x in m.AssemblyReferences.Where(x=>x.Name==Old)){x.Name=New;changes.Add("참조 0Harmony → "+New);}
    if(asm.Name.Name==Old){asm.Name.Name=New;m.Name=New+".dll";outName=New+".dll";changes.Add("어셈블리 이름 0Harmony → "+New);Empty(m,"HarmonyLib.Internal.RuntimeFixes.StackTraceFixes","Install");changes.Add("StackTraceFixes.Install 끔");}
    if(asm.Name.Name=="BepInEx.Preloader"){
     Empty(m,"BepInEx.Preloader.RuntimeFixes.HarmonyInteropFix","Apply");changes.Add("HarmonyInteropFix.Apply 끔");
     int n=0;foreach(var d in m.GetType("BepInEx.Preloader.PreloaderRunner").Methods.Where(x=>x.HasBody))foreach(var i in d.Body.Instructions)if(i.OpCode==OpCodes.Ldstr&&(string)i.Operand==Old+".dll"){i.Operand=New+".dll";n++;}
     if(n!=1)throw new Exception("먼저 올리는 DLL 목록이 다르다: "+n);changes.Add("먼저 올리는 목록 0Harmony.dll → "+New+".dll");}
    if(changes.Count>0){m.Mvid=new Guid(MD5.HashData(System.Text.Encoding.UTF8.GetBytes(Sha(bytes)+"|"+string.Join("|",changes))));var o=new MemoryStream();asm.Write(o,new WriterParameters{Timestamp=0});result=o.ToArray();}}
   File.WriteAllBytes(Path.Combine(dst,outName),result);log.Add(new{source=name,file=outName,source_sha256=Sha(bytes),sha256=Sha(result),changes});
   Console.WriteLine($"{name} → {outName}: {(changes.Count==0?"그대로":string.Join(", ",changes))}");}
  // 남은 것이 없는지 확인
  foreach(var f in Directory.GetFiles(dst,"*.dll")){using var asm=AssemblyDefinition.ReadAssembly(f);if(asm.Name.Name==Old||asm.MainModule.AssemblyReferences.Any(x=>x.Name==Old))throw new Exception("0Harmony 가 남았다: "+f);}
  File.WriteAllText(Path.Combine(dst,"..","core_patch.json"),JsonSerializer.Serialize(log,new JsonSerializerOptions{WriteIndented=true,Encoder=System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping}));return 0;}
}
