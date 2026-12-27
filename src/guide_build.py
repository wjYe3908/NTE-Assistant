"""Build the small Windows Presentation Foundation local video viewer."""
from pathlib import Path
import os
import subprocess


def build_viewer():
    source=Path(__file__).with_name("GuideViewer.cs")
    target=source.parents[1]/"build"/"viewer"/"GuideViewer.exe"
    target.parent.mkdir(parents=True,exist_ok=True)
    framework=Path(os.environ["SystemRoot"])/"Microsoft.NET"/"Framework64"/"v4.0.30319"
    refs=["WindowsBase","PresentationFramework","PresentationCore"]
    args=[str(framework/"csc.exe"),"/nologo","/target:winexe","/optimize+","/codepage:65001",
          "/out:"+str(target),"/r:"+str(framework/"System.Xaml.dll")]
    args+=["/r:"+str(framework/"WPF"/(name+".dll")) for name in refs]
    subprocess.run([*args,str(source)],check=True,creationflags=subprocess.CREATE_NO_WINDOW)
    return target


if __name__=="__main__":
    print(build_viewer())
