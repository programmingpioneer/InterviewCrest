# Local Windows voice adapter. All commands and voice names are fixed.
$ErrorActionPreference='Stop'
[Console]::InputEncoding=[System.Text.Encoding]::UTF8
[Console]::OutputEncoding=[System.Text.Encoding]::UTF8
Add-Type -AssemblyName System.Speech
$data = [Console]::In.ReadToEnd() | ConvertFrom-Json
$voices=@{'studio:alex'='Microsoft David Desktop';'studio:maya'='Microsoft Zira Desktop'}
if ($data.action -eq 'catalog') {
  $s=New-Object System.Speech.Synthesis.SpeechSynthesizer
  try {
    $names=@($s.GetInstalledVoices() | Where-Object {$_.Enabled} | ForEach-Object {$_.VoiceInfo.Name})
    $available=@($voices.Keys | Where-Object {$names -contains $voices[$_]})
    ConvertTo-Json -InputObject $available -Compress
  } finally {$s.Dispose()}
  exit 0
}
if ($data.action -ne 'speak' -or -not $voices.ContainsKey([string]$data.voice) -or $data.text.Length -lt 1 -or $data.text.Length -gt 500) {throw 'Invalid speech request'}
$rates=@{'0.85'=-1;'1'=0;'1.15'=1;'1.25'=2}
if (-not $rates.ContainsKey([string]$data.rate)) {throw 'Invalid rate'}
Add-Type -ReferencedAssemblies System.Speech -TypeDefinition @'
using System;
using System.IO;
using System.Collections.Generic;
using System.Speech.Synthesis;
public class ICStudioResult {
 public string audio;
 public int[][] cues;
}
public static class ICStudioSpeech {
 public static ICStudioResult Run(string voice,string text,int rate) {
   var cues=new List<int[]>();
   using(var ms=new MemoryStream()) {
    using(var s=new SpeechSynthesizer()) {
     s.SelectVoice(voice);s.Rate=rate;s.Volume=90;
     s.VisemeReached+=(sender,e)=>{lock(cues) cues.Add(new int[]{(int)Math.Round(e.AudioPosition.TotalMilliseconds),e.Viseme,(int)Math.Round(e.Duration.TotalMilliseconds)});};
     s.SetOutputToWaveStream(ms);
     s.Speak(text);s.SetOutputToNull();
    }
    return new ICStudioResult{audio=Convert.ToBase64String(ms.ToArray()),cues=cues.ToArray()};
   }
 }
}
'@
$result=[ICStudioSpeech]::Run($voices[[string]$data.voice],[string]$data.text,$rates[[string]$data.rate])
@{audio=$result.audio;cues=$result.cues} | ConvertTo-Json -Depth 5 -Compress
