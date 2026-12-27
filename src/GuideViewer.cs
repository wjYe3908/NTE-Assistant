using System;
using System.IO;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Controls.Primitives;
using System.Windows.Input;
using System.Windows.Interop;
using System.Windows.Media;
using System.Windows.Threading;

class GuideViewer : Window {
    readonly MediaElement video = new MediaElement();
    readonly Slider seek = new Slider();
    readonly TextBlock clock = new TextBlock();
    readonly Button play;
    bool playing, updating;
    int seconds;
    readonly bool probe;
    int result=1;

    Button Add(StackPanel panel,string name,Action action) {
        var b=new Button {Content=name,Margin=new Thickness(2),Padding=new Thickness(6,3,6,3),
                          Focusable=false,Background=Brushes.White,BorderThickness=new Thickness(0)};
        b.Click+=delegate {action();};
        panel.Children.Add(b);
        return b;
    }
    void Toggle() {
        if(playing) video.Pause(); else video.Play();
        playing=!playing;
        play.Content=playing?"暂停":"播放";
    }
    void Jump(double value) {
        if(video.NaturalDuration.HasTimeSpan)
            video.Position=TimeSpan.FromSeconds(Math.Max(0,Math.Min(value,seek.Maximum)));
    }
    string Stamp(double value) {
        return ((int)value/60).ToString("00")+":"+((int)value%60).ToString("00");
    }
    GuideViewer(string file,bool check) {
        probe=check;
        Title="异环助手 · 攻略小窗";
        Width=560; Height=396; MinWidth=470; MinHeight=260;
        Topmost=!probe;
        WindowStartupLocation=WindowStartupLocation.CenterScreen;
        Background=Brushes.Black;
        var layout=new DockPanel();
        Content=layout;
        var tools=new StackPanel {Orientation=Orientation.Horizontal,Background=Brushes.WhiteSmoke};
        DockPanel.SetDock(tools,Dock.Bottom);
        layout.Children.Add(tools);
        play=Add(tools,"播放",Toggle);
        Add(tools,"−5 秒",delegate {Jump(video.Position.TotalSeconds-5);});
        Add(tools,"+5 秒",delegate {Jump(video.Position.TotalSeconds+5);});
        var pin=Add(tools,"已置顶",delegate {});
        pin.Click+=delegate {Topmost=!Topmost;pin.Content=Topmost?"已置顶":"置顶";};
        var mute=Add(tools,"静音",delegate {});
        mute.Click+=delegate {video.IsMuted=!video.IsMuted;mute.Content=video.IsMuted?"取消静音":"静音";};
        tools.Children.Add(new TextBlock {Text="不透明度",VerticalAlignment=VerticalAlignment.Center});
        var alpha=new Slider {Minimum=.35,Maximum=1,Value=1,Width=66,VerticalAlignment=VerticalAlignment.Center};
        alpha.ValueChanged+=delegate {Opacity=alpha.Value;};
        tools.Children.Add(alpha);
        clock.VerticalAlignment=VerticalAlignment.Center;
        tools.Children.Add(clock);
        seek.Background=Brushes.WhiteSmoke;
        seek.IsMoveToPointEnabled=true;
        seek.ValueChanged+=delegate {if(!updating) Jump(seek.Value);};
        DockPanel.SetDock(seek,Dock.Bottom);
        layout.Children.Add(seek);
        video.LoadedBehavior=MediaState.Manual;
        video.UnloadedBehavior=MediaState.Close;
        video.IsMuted=probe;
        video.Stretch=Stretch.Uniform;
        layout.Children.Add(video);
        video.MouseLeftButtonDown+=delegate {Toggle();};
        PreviewKeyDown+=(sender,e)=>{
            if(e.Key==Key.Space) Toggle();
            else if(e.Key==Key.Left) Jump(video.Position.TotalSeconds-5);
            else if(e.Key==Key.Right) Jump(video.Position.TotalSeconds+5);
            else if(e.Key==Key.Escape) Close();
            else return;
            e.Handled=true;
        };
        SourceInitialized+=delegate {
            var source=HwndSource.FromHwnd(new WindowInteropHelper(this).Handle);
            source.AddHook(delegate(IntPtr hwnd,int msg,IntPtr command,IntPtr data,ref bool handled) {
                if(msg==0x8041 && !probe && WindowState!=WindowState.Minimized) {
                    switch(command.ToInt64()) {
                        case 1: Toggle(); break;
                        case 2: Jump(video.Position.TotalSeconds-5); break;
                        case 3: Jump(video.Position.TotalSeconds+5); break;
                        case 4: mute.RaiseEvent(new RoutedEventArgs(Button.ClickEvent)); break;
                    }
                    handled=true;
                }
                return IntPtr.Zero;
            });
        };
        var timer=new DispatcherTimer {Interval=TimeSpan.FromMilliseconds(250)};
        timer.Tick+=delegate {
            if(probe && ++seconds>48) {Close();return;}
            updating=true;
            if(!seek.IsMouseCaptureWithin) seek.Value=video.Position.TotalSeconds;
            clock.Text=Stamp(video.Position.TotalSeconds)+" / "+Stamp(seek.Maximum);
            updating=false;
        };
        video.MediaOpened+=delegate {
            if(video.NaturalDuration.HasTimeSpan) seek.Maximum=video.NaturalDuration.TimeSpan.TotalSeconds;
            if(probe) {
                result=video.NaturalVideoWidth>0 && video.NaturalDuration.HasTimeSpan ? 0 : 2;
                Close();
            }
        };
        video.MediaEnded+=delegate {video.Pause();Jump(0);playing=false;play.Content="播放";};
        video.MediaFailed+=delegate {
            if(!probe) MessageBox.Show(this,"系统无法播放该视频，请检查文件或解码器。","攻略小窗");
            Close();
        };
        StateChanged+=delegate {if(WindowState==WindowState.Minimized && playing) Toggle();};
        Closed+=delegate {timer.Stop();video.Close();};
        if(probe) {ShowActivated=false;ShowInTaskbar=false;Opacity=0;}
        Loaded+=delegate {timer.Start();video.Source=new Uri(file);video.Pause();};
    }
    [STAThread]
    static int Main(string[] args) {
        if(args.Length<1 || !File.Exists(args[0])) return 3;
        string file=Path.GetFullPath(args[0]);
        if(new Uri(file).IsUnc) return 4;
        var app=new Application();
        var win=new GuideViewer(file,args.Length==2 && args[1]=="--probe");
        app.Run(win);
        return win.probe?win.result:0;
    }
}
