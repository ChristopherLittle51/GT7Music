// SPDX-License-Identifier: GPL-2.0-only
// FEAT-GT7-918: self-contained settings control for the RyGT mod host v1.
using System;
using System.Collections.Generic;
using System.Drawing;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text;
using System.Windows.Forms;
using System.Web.Script.Serialization;

namespace RyGTMod
{
    public static class Settings
    {
        public static Control Create(string directory) { return new MusicPanel(directory); }
    }

    public sealed class Song
    {
        public string path { get; set; }
        public string title { get; set; }
        public string artist { get; set; }
        public List<string> scenes { get; set; }
    }

    public sealed class Policy
    {
        public bool only { get; set; }
        public bool disabled { get; set; }
        public bool shuffle { get; set; }
    }

    sealed class MusicPanel : UserControl
    {
        readonly string folder;
        readonly JavaScriptSerializer json = new JavaScriptSerializer();
        readonly List<Song> songs;
        readonly Dictionary<string, Policy> options;
        readonly Dictionary<string, string> labels;
        readonly ListBox tracks = new ListBox();
        readonly TextBox title = new TextBox(), artist = new TextBox();
        readonly CheckedListBox locations = new CheckedListBox();
        readonly ComboBox scene = new ComboBox(), mode = new ComboBox();
        readonly CheckBox shuffle = new CheckBox();
        readonly Label status = new Label();
        readonly Timer timer = new Timer { Interval = 450 };
        readonly List<Control> editors = new List<Control>();
        readonly Color field = Color.FromArgb(39, 48, 62);
        readonly bool wine;
        bool updating;
        string job;
        List<Song> pending;
        public sealed class CreditsResult
        {
            public string job { get; set; }
            public List<Song> songs { get; set; }
        }
        Process builder;
        string Key { get { return labels.Keys.ElementAt(scene.SelectedIndex); } }
        Song Current { get { return tracks.SelectedIndex < 0 ? null : songs[tracks.SelectedIndex]; } }

        T Read<T>(string name) where T : new()
        {
            var path = Path.Combine(folder, name);
            return File.Exists(path) ? json.Deserialize<T>(File.ReadAllText(path)) : new T();
        }

        void Write(string name, object value)
        {
            string path = Path.Combine(folder, name), tmp = path + ".new";
            File.WriteAllText(tmp, json.Serialize(value), new UTF8Encoding(false));
            if (File.Exists(path)) File.Replace(tmp, path, null);
            else File.Move(tmp, path);
        }

        void Add(Control c, int x, int y, int width, int height, string text)
        {
            c.SetBounds(x, y, width, height);
            c.Text = text;
            c.ForeColor = Color.WhiteSmoke;
            c.BackColor = c is Label || c is CheckBox ? BackColor : field;
            if (c is Button) ((Button)c).FlatStyle = FlatStyle.Flat;
            if (c is ComboBox) ((ComboBox)c).DropDownStyle = ComboBoxStyle.DropDownList;
            if (!(c is Label)) editors.Add(c);
            Controls.Add(c);
        }

        void ActionButton(string text, int x, int y, int width, Action action)
        {
            var button = new Button();
            Add(button, x, y, width, 31, text);
            button.Click += delegate
            {
                try { action(); }
                catch (Exception e) { status.Text = e.Message; }
            };
        }

        internal MusicPanel(string directory)
        {
            folder = directory;
            wine = Directory.Exists(@"Z:\usr\bin");
            BackColor = Color.FromArgb(24, 30, 40);
            Font = new Font(SystemFonts.MessageBoxFont.FontFamily, 9.5f);
            MinimumSize = new Size(680,405);
            songs = Read<List<Song>>("songs.json");
            options = Read<Dictionary<string,Policy>>("playback.json");
            labels = Read<Dictionary<string,string>>("scenes.json");
            foreach (string key in Read<Dictionary<string,string[]>>("locations.json").Keys)
                if (!labels.ContainsKey(key)) labels.Add(key,key);
            if (labels.Count == 0) throw new InvalidDataException("Missing scenes.json");
            foreach (string key in labels.Keys)
                if (!options.ContainsKey(key)) options.Add(key,new Policy());
            Add(new Label(), 10, 9, 280, 22, "LIBRARY");
            Add(tracks,10,34,306,142,"");
            tracks.IntegralHeight = false;
            tracks.HorizontalScrollbar = true;
            ActionButton("Add files",10,180,95,AddFiles);
            ActionButton("Remove",112,180,90,delegate {
                int index=tracks.SelectedIndex;
                if (index<0) return;
                songs.RemoveAt(index);
                Reload(Math.Min(index,songs.Count-1));
            });
            ActionButton("Up",209,180,49,delegate { MoveSong(-1); });
            ActionButton("Down",264,180,55,delegate { MoveSong(1); });
            Add(new Label(),330,9,330,22,"SELECTED SONG   /   Title and artist");
            Add(title,330,34,337,25,"");
            Add(artist,330,65,337,25,"");
            Add(new Label(),330,99,320,22,"Play this song in");
            Add(locations,330,124,337,149,"");
            locations.IntegralHeight = false;
            locations.CheckOnClick = true;
            Add(new Label(),10,226,304,22,"PLAYBACK BY LOCATION");
            Add(scene,10,251,306,28,"");
            Add(mode,10,286,204,28,"");
            Add(shuffle,219,286,104,27,"Shuffle");
            ActionButton("All locations",330,284,155,delegate { Mark(true); });
            ActionButton("None",495,284,100,delegate { Mark(false); });
            Add(status,10,330,477,72,"Apply saves all edits and rebuilds the offline profile.");
            ActionButton("Apply music",495,331,172,ApplyMusic);
            foreach (string name in labels.Values) { scene.Items.Add(name); locations.Items.Add(name); }
            mode.Items.AddRange(new string[]{"Mix with GT7","Custom songs only","GT7 only"});
            scene.SelectedIndexChanged += delegate {
                updating=true;
                var policy=options[Key];
                mode.SelectedIndex=policy.disabled?2:(policy.only?1:0);
                shuffle.Checked=policy.shuffle;
                updating=false;
            };
            mode.SelectedIndexChanged += delegate {
                if (updating) return;
                options[Key].disabled=mode.SelectedIndex==2;
                options[Key].only=mode.SelectedIndex==1;
            };
            shuffle.CheckedChanged += delegate { if (!updating) options[Key].shuffle=shuffle.Checked; };
            tracks.SelectedIndexChanged += delegate { ShowSong(); };
            title.TextChanged += delegate {
                if (!updating && Current!=null) {
                    Current.title=title.Text;
                    updating=true;
                    tracks.Items[tracks.SelectedIndex]=title.Text;
                    updating=false;
                }
            };
            artist.TextChanged += delegate { if (!updating && Current!=null) Current.artist=artist.Text; };
            locations.ItemCheck += delegate(object sender, ItemCheckEventArgs e) {
                if (updating || Current==null) return;
                var key=labels.Keys.ElementAt(e.Index);
                Current.scenes.Remove(key);
                if (e.NewValue==CheckState.Checked) Current.scenes.Add(key);
            };
            scene.SelectedIndex=0;
            Reload(songs.Count>0?0:-1);
            timer.Tick += delegate { try { Poll(); } catch (Exception e) { Finish(e.Message); } };
            Disposed += delegate { timer.Dispose(); if(builder!=null) builder.Dispose(); };
        }

        void Mark(bool value)
        {
            if (Current!=null)
                for (int i=0;i<labels.Count;i++) locations.SetItemChecked(i,value);
        }

        void Reload(int index)
        {
            updating=true;
            tracks.Items.Clear();
            foreach (var song in songs) tracks.Items.Add(song.title ?? Path.GetFileName(song.path));
            tracks.SelectedIndex=index;
            updating=false;
            ShowSong();
        }

        void ShowSong()
        {
            if (updating) return;
            updating=true;
            var song=Current;
            title.Enabled=artist.Enabled=locations.Enabled=song!=null;
            title.Text=song==null?"":song.title;
            artist.Text=song==null?"":song.artist;
            int i=0;
            foreach (string key in labels.Keys)
                locations.SetItemChecked(i++,song!=null && song.scenes.Contains(key));
            updating=false;
        }

        void MoveSong(int delta)
        {
            int i=tracks.SelectedIndex;
            if (i<0 || i+delta<0 || i+delta>=songs.Count) return;
            var song=songs[i]; songs.RemoveAt(i); songs.Insert(i+delta,song); Reload(i+delta);
        }

        void AddFiles()
        {
            using (var dialog=new OpenFileDialog { Multiselect=true, Filter="Music|*.mp3;*.wav;*.flac;*.ogg;*.m4a;*.opus;*.aac|All files|*.*" })
            {
                if (dialog.ShowDialog(this)!=DialogResult.OK) return;
                ImportFiles(dialog.FileNames);
            }
        }

        void ImportFiles(string[] files)
        {
            var known=new HashSet<string>(songs.Select(s=>s.path),wine?StringComparer.Ordinal:StringComparer.OrdinalIgnoreCase);
            var batch=new List<Song>();
            foreach (var file in files)
            {
                string path=file;
                if (wine) {
                    if (!path.StartsWith(@"Z:\",StringComparison.OrdinalIgnoreCase))
                        throw new InvalidDataException("On Proton select files through Z: so Linux can read them.");
                    path=path.Substring(2).Replace('\\','/');
                }
                if (known.Add(path))
                    batch.Add(new Song { path=path,title=Path.GetFileNameWithoutExtension(file),artist="",scenes=labels.Keys.ToList() });
            }
            if (batch.Count==0) { status.Text="These songs are already in the library."; return; }
            pending=batch;
            try { StartJob(true); }
            catch (Exception) { CompleteImport(false); }
        }

        void CompleteImport(bool success)
        {
            var batch=pending;
            pending=null;
            int first=songs.Count, failed=0;
            var result=success?Read<CreditsResult>(".credits-output"):null;
            if (result!=null) File.Delete(Path.Combine(folder,".credits-output"));
            bool valid=result!=null && result.job==job && result.songs!=null && result.songs.Count==batch.Count;
            for (int i=0;i<batch.Count;i++)
            {
                var tags=valid?result.songs[i]:null;
                if (tags==null) { failed++; continue; }
                if (!string.IsNullOrWhiteSpace(tags.title)) batch[i].title=tags.title;
                batch[i].artist=tags.artist??"";
            }
            songs.AddRange(batch);
            Reload(first);
            Finish(failed==0?"Added "+batch.Count+" songs. Review credits before applying.":"Could not read tags for "+failed+" files. Used filenames.");
        }

        void ApplyMusic()
        {
            if (songs.Any(s=>string.IsNullOrWhiteSpace(s.title))) throw new InvalidDataException("Give each song a title.");
            Write("songs.json",songs);
            Write("playback.json",options);
            StartJob(false);
        }

        void StartJob(bool importing)
        {
            job=(importing?"credits-":"")+Guid.NewGuid().ToString("N");
            if (importing) Write(".credits-input",new {job=job,paths=pending.Select(s=>s.path).ToArray()});
            if (wine)
            {
                string heartbeat=Path.Combine(folder,".manager-alive");
                if (!File.Exists(heartbeat) || (DateTime.UtcNow-File.GetLastWriteTimeUtc(heartbeat)).TotalSeconds>10)
                    throw new InvalidOperationException("Saved. Start RyGT with with-manager.sh to apply from Proton.");
                Write(".apply-request",job);
            }
            else
            {
                string local=Path.Combine(folder,@".venv\Scripts\python.exe");
                string script=importing?"credits.py":"install.py";
                var start=new ProcessStartInfo(File.Exists(local)?local:"py.exe",File.Exists(local)?script:"-3 "+script)
                { WorkingDirectory=folder,UseShellExecute=false,CreateNoWindow=true };
                builder=Process.Start(start);
            }
            foreach (Control c in editors) c.Enabled=false;
            status.Text=importing?"Reading embedded titles and artists...":"Preparing music. Wait here for completion.";
            timer.Start();
        }

        void Finish(string text)
        {
            if (pending!=null) { CompleteImport(false); return; }
            timer.Stop();
            foreach (Control c in editors) c.Enabled=true;
            ShowSong();
            status.Text=text;
        }

        void Poll()
        {
            const string ok="Applied. Click Enable above to use this build.";
            if (!wine)
            {
                if (!builder.HasExited) return;
                if (pending!=null) CompleteImport(builder.ExitCode==0);
                else Finish(builder.ExitCode==0?ok:"Build failed. Check Python, FFmpeg and offline mode. Run Start.cmd for details.");
                builder.Dispose(); builder=null;
                return;
            }
            string path=Path.Combine(folder,".apply-result");
            if (!File.Exists(path) || !File.ReadAllText(path).StartsWith(job+"\n")) {
                if ((DateTime.UtcNow-File.GetLastWriteTimeUtc(Path.Combine(folder,".manager-alive"))).TotalSeconds>15)
                    Finish("The Linux helper stopped. Restart with with-manager.sh.");
                return;
            }
            var result=File.ReadAllText(path).Substring(job.Length+1);
            if (pending!=null) CompleteImport(result=="OK");
            else Finish(result=="OK"?ok:result);
        }
    }
}
