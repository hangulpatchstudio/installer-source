using System; using System.Linq; using Mono.Cecil; using Mono.Cecil.Cil;
var m=ModuleDefinition.ReadModule(args[0],new ReaderParameters{InMemory=true});
int hit=0;
foreach(var t in m.GetTypes().Where(t=>t.Name.Contains("GetFieldDefaultValue"))){ Console.WriteLine(t.FullName);
 foreach(var me in t.Methods.Where(x=>x.HasBody)) foreach(var i in me.Body.Instructions.Where(i=>i.OpCode==OpCodes.Ldstr)){ var s=(string)i.Operand; bool bin=s.Any(c=>c<32||c>126); Console.WriteLine($"  {me.Name}: "+(bin?string.Join(" ",s.Select(c=>((int)c).ToString("X2"))):s));
  if(args.Length>1&&bin&&s.StartsWith("\x48\x89\x5C\x24\x08\x48\x89\x74\x24\x10\x57\x48\x83\xEC\x40\x48\x8B\x41\x10")){ i.Operand=new string(s.Select((c,k)=>k<4?(char)0xF1:c).ToArray()); hit++; } } }
Console.WriteLine("바꾼 조건 "+hit); if(args.Length>1&&hit>0) m.Write(args[1]);
