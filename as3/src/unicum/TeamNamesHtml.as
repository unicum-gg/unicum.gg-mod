package unicum
{
   import flash.display.DisplayObjectContainer;
   import flash.events.Event;
   import flash.text.TextField;
   import flash.utils.Dictionary;
   import net.wg.infrastructure.base.AbstractView;

   // Lets a battle's team names show the unicum.gg badge after them.
   //
   // The loading screen and the Tab screen set each team name with
   // TextField.text, where an <IMG> is shown as written. Python appends the
   // badge's <IMG> to the name all the same (src/unicum/battle.py), and this
   // view, loaded into the battle app by src/unicum/views.py, finds those
   // fields and re-sets a name that carries a tag as htmlText. A name without
   // a tag is never touched.
   //
   // The fields are found by their names -- team1TF/team2TF on stats tables,
   // team1Text/team2Text on loading forms -- rather than by class, so a mode
   // with its own table class (Onslaught's is not in the decompiled sources)
   // is covered as long as it keeps the names. A screen arrives as one display
   // object with its fields already inside, so each added object is searched
   // down to MAX_DEPTH, once.
   //
   // The same search finds the screens VehicleMarkers draws beside the
   // vehicle icons; Python sets the three public strings below.
   public class TeamNamesHtml extends AbstractView
   {
      private static const FIELDS:Array = ["team1TF", "team2TF", "team1Text", "team2Text"];

      // The loading screen's team names, whose average this view hides itself.
      private static const LOADING_FIELDS:Array = ["team1Text", "team2Text"];

      private static const MAX_DEPTH:int = 16;

      // Frames between two attempts to find the client's screens again, while
      // none has been found yet. The search is one-shot per object and the
      // only other way in is Event.ADDED, so a screen that was already built
      // when this view started, and whose own ADDED therefore never reaches
      // us, is invisible forever. That is survivable while the view loads
      // before the battle page; 2.4.1.0 no longer guarantees that order, and
      // the result is a view that runs, is told everything, and draws nothing.
      // Half a second is far below anything a player notices and costs one
      // walk of a tree that is only walked while it has produced nothing.
      private static const RESCAN_FRAMES:int = 30;

      // And a ceiling, because a mode that has no players panel at all would
      // otherwise walk the display tree every half second for the whole
      // battle. Sixty tries is half a minute, well past the point where a
      // screen that is coming has come.
      private static const MAX_SCANS:int = 60;

      // field -> its name in FIELDS
      private var _fields:Dictionary = new Dictionary(true);

      // loading screen team name -> the text it shows with its average taken out
      private var _stripped:Dictionary = new Dictionary(true);

      private var _searched:Dictionary = new Dictionary(true);

      private var _sinceScan:int = 0;

      private var _scans:int = 0;

      private var _markers:VehicleMarkers = new VehicleMarkers();

      // field -> [the text the client set, the same text once shown as HTML]
      private var _names:Dictionary = new Dictionary(true);

      // One vehicle a line: "id TAB badge TAB its width TAB flags TAB their width".
      public var markersText:String = null;

      // The names of the columns and the width each was drawn to, tab
      // separated (src/unicum/statistics/battle/teams.py). Its own property
      // rather than a rider on a team name: two of the three screens have no
      // team name to ride on, and those are the two that were drawing columns
      // nobody had named.
      public var columnsText:String = null;

      // Each side's average figures, for a screen that has no team name of
      // its own to carry one (statistics/battle/averages.py).
      public var leftAverage:String = null;

      public var rightAverage:String = null;

      // Each team's vehicle ids, top row first, comma separated.
      public var leftIds:String = null;

      public var rightIds:String = null;

      // True while a screen's ratings wait for the extended info key (Alt):
      // it draws none, and no team average either.
      public var panelHidden:Boolean = false;

      public var tabHidden:Boolean = false;

      public var loadingHidden:Boolean = false;

      // The unicum.gg tab of the settings window, opened from the battle's menu.
      private var _settingsTabs:SettingsTabs;

      public function get settingsTab() : String
      {
         return "";
      }

      // The page of the settings window's unicum.gg tab (src/unicum/settings_tab.py).
      public function set settingsTab(value:String) : void
      {
         SettingsTab.page = value;
      }

      // What the tab's buttons, Apply or OK sent, for Python to take. A call,
      // not a property: the proxy Python holds this view by reads a property
      // once and answers with that value ever after, so anything the tab sent
      // later would pile up unread. The call hands the lines over and leaves
      // none behind.
      public function takeSettingsTabOut() : String
      {
         return SettingsTab.take();
      }

      // The same, as a property, for a client whose proxy cannot call it.
      // Read once by the proxy and answered from its copy ever after, so it
      // is a fallback only.
      public function get settingsTabOut() : String
      {
         return SettingsTab.take();
      }

      public function TeamNamesHtml()
      {
         super();
      }

      override protected function configUI() : void
      {
         super.configUI();
         mouseEnabled = false;
         mouseChildren = false;
         if(App.stage != null)
         {
            App.stage.addEventListener(Event.ADDED, this.onAdded, true, 0, true);
         }
         addEventListener(Event.ENTER_FRAME, this.onFrame);
         this._settingsTabs = new SettingsTabs(this);
         // Screens drawn before this view loaded: Onslaught builds its stats
         // table first, and a hot reload finds everything already there. When
         // this finds nothing, `rescan` keeps looking rather than giving up.
         if(App.stage != null)
         {
            this.search(App.stage, 0);
         }
      }

      override protected function onDispose() : void
      {
         if(App.stage != null)
         {
            App.stage.removeEventListener(Event.ADDED, this.onAdded, true);
         }
         removeEventListener(Event.ENTER_FRAME, this.onFrame);
         this._settingsTabs.dispose();
         this._fields = new Dictionary(true);
         this._stripped = new Dictionary(true);
         this._searched = new Dictionary(true);
         this._names = new Dictionary(true);
         this._markers.dispose();
         super.onDispose();
      }

      // Takes a loading screen team name's average out while hidden, and gives
      // it back after; a name the client has set since is left to it.
      private function hideAverage(field:TextField, hidden:Boolean) : void
      {
         var names:Array = this._names[field] as Array;
         if(names == null)
         {
            return;
         }
         var stripped:* = this._stripped[field];
         if(hidden && stripped === undefined && field.text == names[1])
         {
            var found:Object = VehicleMarkers.AVERAGE.exec(names[0]);
            if(found != null)
            {
               field.htmlText = found[1];
               this._stripped[field] = field.text;
            }
         }
         else if(!hidden && stripped !== undefined)
         {
            if(field.text == stripped)
            {
               field.htmlText = VehicleMarkers.onlyFigures(names[0]);
               names[1] = field.text;
            }
            delete this._stripped[field];
         }
      }

      private function onAdded(event:Event) : void
      {
         this.search(event.target, 0);
      }

      // Look again, while there is still nothing to draw into.
      private function rescan() : void
      {
         // All three kinds, not any one of them: a battle shows the loading
         // screen first, and settling for that left the panel and the table
         // unsearched for the rest of the battle.
         if(this._markers.found() >= 3 || this._scans >= MAX_SCANS)
         {
            return;
         }
         this._sinceScan++;
         if(this._sinceScan < RESCAN_FRAMES)
         {
            return;
         }
         this._sinceScan = 0;
         this._scans++;
         // Cleared, because the search marks every object it visits and skips
         // it ever after: a container visited before its children existed
         // would never be looked into again, which is the case this exists
         // for. Only reached while nothing has been found, so it stops costing
         // anything the moment it works.
         this._searched = new Dictionary(true);
         if(App.stage != null)
         {
            this.search(App.stage, 0);
         }
      }

      private function search(target:Object, depth:int) : void
      {
         if(target == null || this._searched[target])
         {
            return;
         }
         this._searched[target] = true;
         this.inspect(target);
         this._markers.inspect(target);
         var container:DisplayObjectContainer = target as DisplayObjectContainer;
         if(container == null || depth >= MAX_DEPTH)
         {
            return;
         }
         for(var i:int = 0; i < container.numChildren; i++)
         {
            this.search(container.getChildAt(i), depth + 1);
         }
      }

      private function inspect(target:Object) : void
      {
         for each(var name:String in FIELDS)
         {
            var field:TextField = null;
            try
            {
               field = target[name] as TextField;
            }
            catch(e:Error)
            {
               // Not a property of this class; most added objects have none.
            }
            if(field != null)
            {
               this._fields[field] = name;
            }
         }
      }

      // Every frame: a name the client has just set as text would otherwise
      // show its raw tag until the next check. There are four fields at most.
      // A row the panel has just moved takes its markers along the same way.
      private function onFrame(event:Event) : void
      {
         this.rescan();
         this._markers.update(this.markersText, this.leftIds, this.rightIds, this._names, this.panelHidden,
                              this.tabHidden, this.loadingHidden, this.columnsText,
                              this.panelHidden ? null : this.leftAverage,
                              this.panelHidden ? null : this.rightAverage);
         for(var key:Object in this._fields)
         {
            var field:TextField = key as TextField;
            if(field == null)
            {
               continue;
            }
            // Once shown as HTML, .text no longer contains the tag, so a name
            // is converted once each time the client sets it.
            if(field.text.indexOf("<IMG") >= 0)
            {
               // Shown without the column names behind the tabs: they are
               // for VehicleMarkers to stand above the figures, where there
               // is a column to stand over, and inline after the figures
               // they would just be two more badges nobody can read. What
               // was set is kept whole all the same, because that is where
               // VehicleMarkers reads them from.
               var set:String = field.text;
               field.htmlText = VehicleMarkers.onlyFigures(set);
               this._names[field] = [set, field.text];
               delete this._stripped[field];
            }
            if(LOADING_FIELDS.indexOf(this._fields[key]) >= 0)
            {
               this.hideAverage(field, this.loadingHidden);
            }
         }
      }
   }
}
