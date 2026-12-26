using System;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Windows.Forms;
using System.Diagnostics;
class Setup {
 [STAThread] static int Main(string[] args){
  bool check=args.Length==1 && args[0]=="--verify";
  string target=check?Path.Combine(Path.GetTempPath(),"XiaolingCheck-"+Guid.NewGuid()):Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"Programs","Xiaoling");
  try {
   if(!check && MessageBox.Show("将小聆安装到 "+target+" 并创建桌面快捷方式。请先从托盘退出旧版本。","小聆安装",MessageBoxButtons.OKCancel)!=DialogResult.OK)return 0;
   if(!check && Directory.Exists(target) && Directory.GetFileSystemEntries(target).Length>0)throw new Exception("安装目录已存在，请先退出小聆，备份并重命名原目录。");
   using(Stream stream=Assembly.GetExecutingAssembly().GetManifestResourceStream("app.zip"))
   using(var zip=new ZipArchive(stream,ZipArchiveMode.Read))zip.ExtractToDirectory(target);
   string exe=Path.Combine(target,"Xiaoling.exe");
   if(!File.Exists(exe))throw new Exception("缺少程序文件");
   if(check){Console.WriteLine(target);return 0;}
   dynamic shell=Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
   dynamic link=shell.CreateShortcut(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory),"小聆.lnk"));
   link.TargetPath=exe;link.WorkingDirectory=target;link.IconLocation=exe+",0";link.Save();
   if(MessageBox.Show("安装完成，现在启动小聆？","小聆",MessageBoxButtons.YesNo)==DialogResult.Yes)Process.Start(new ProcessStartInfo(exe){WorkingDirectory=target});
   return 0;
  } catch(Exception e){if(!check)MessageBox.Show(e.Message,"安装失败");return 1;}
 }
}
