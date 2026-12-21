package unicum
{
   import flash.display.DisplayObject;
   import flash.display.DisplayObjectContainer;
   import flash.geom.Point;
   import flash.geom.Rectangle;
   import flash.text.TextField;
   import flash.text.TextFormat;
   import flash.text.TextFormatAlign;
   import flash.utils.Dictionary;
   import flash.utils.getTimer;

   // Rating badge and flags for each player in the battle's Scaleform
   // screens, the badge nearest the row. In the players panel they sit beside
   // the vehicle icon: right of it for allies, left of it for enemies, where
   // the icon is nearest the middle of the screen. A Tab table packs a row
   // from edge to edge, so there they sit outside each team's rows, where the
   // team's average joins its badge column on the team name's line.
   //
   // Part of the battle view (TeamNamesHtml.as); Python (src/unicum/battle.py)
   // gives the markup per vehicle and the order of each team.
   //
   // No row names its vehicle, but every one of these screens lays a team out
   // in the order the statistics controller sends (leftItemsIDs /
   // rightItemsIDs), so a row's place gives its vehicle:
   //
   //   players panel   an object with listLeft and listRight; each list has
   //                   a container of rows, each with its vehicleIcon, set at
   //                   the row height times its place in that order; rows in
   //                   more than one column are left alone
   //   Tab (tables)    an object with vehicleIconCollection, one icon per
   //                   row of both teams; which half is which varies by mode,
   //                   so a team is the icons on its side of the screen
   //   loading screen  an object with vehicleIconsAlly and vehicleIconsEnemy
   //
   // The random battle's Tab is Gameface and has no such objects.
   //
   // A team's markers form two columns, badges then flags, so they line up
   // however wide each vehicle's icon is drawn or each rating is written.
   //
   // The client already puts things on that side of the icon -- health bars,
   // chat command pings, spotted indicators, prestige -- and each mode or mod
   // may add its own. So rather than a list per mode, the columns start past
   // the farthest visible neighbour on their side, in the icons' band:
   // whatever shows there pushes them out, and they come back when it hides.
   public class VehicleMarkers
   {
      // Between the icon's edge and the badge column.
      private static const GAP:int = 6;

      // Between the badge column and the flags column.
      private static const SPACE:int = 4;

      // A TextField's gutter, before its first image.
      private static const GUTTER:int = 2;

      // What `setField` adds to a field's width past its content and its two
      // gutters. Named because the right-aligned side has to undo it: a
      // left-aligned field is placed by where its content STARTS, which the
      // gutter alone accounts for, and a right-aligned one by where its
      // content ENDS, which this sits past.
      private static const SLACK:int = 2;

      // Slack past what a row is measured at, so nothing is clipped by the
      // field's own edge when the font disagrees with the measure.
      private static const ROOM:int = 24;

      private static const HEIGHT:int = 20;

      // A field draws its images this much higher than its middle (measured
      // in the players panel: a badge's centre 2px above its row's), so a
      // field centred on a row is lowered by it.
      private static const IMAGE_RISE:int = 2;

      // Wider than any neighbour: a row background spans the whole row.
      private static const MAX_NEIGHBOUR_WIDTH:int = 200;

      private static const NAME:String = "unicumMarkers";

      // A team name the client set with its average: "name  <average sign> <IMG .../>".
      public static const AVERAGE:RegExp = /^(.*?)\s*\u00d8\s*(<IMG.*)$/s;

      private static const WIDTH:RegExp = /width="(\d+)"/i;

      // One slot of a row, however it was drawn: a badge, a figure that
      // could not be drawn as one and came as coloured text, or the bare
      // digits left when even that has no colour. Nothing else appears in a
      // figures group -- the flags travel as their own group, whole.
      private static const SLOTS:RegExp = /<IMG[^>]*>|<font[^>]*>.*?<\/font>|[^\s<]+/gi;

      // The same, every match of it. A team average was one badge when
      // this was written and is two since the win rate joined it, and a
      // field sized from the first `width` alone clips everything after
      // it -- the figure is drawn, in a box one badge wide.
      private static const WIDTHS:RegExp = /width="(\d+)"/gi;

      // Between two badges in one field, matching the space the markup
      // puts there and what Python measures it at (battle/markup.py).
      private static const BADGE_GAP:int = 4;

      // Where a team's column names start in its field list, after the
      // badges and the average sign, and how far above the figures they sit.
      private static const CAPTION_FIELD:int = 2;

      private static const CAPTION_GAP:int = 1;

      // A header's fields: the side's average, then one per column name.
      private static const AVERAGE_FIELD:int = 0;

      private static const NAME_FIELD:int = 1;

      private static const HEIGHTS:RegExp = /height="(\d+)"/i;

      // Backgrounds and hit areas, which lie under the icon and its neighbours.
      private static const BACKGROUND:RegExp = /(bg|hit|background)$/i;

      // vehicle id -> [badge html, badge width, flags html, flags width]
      private var _markers:Object = {};

      private var _left:Array = [];

      private var _right:Array = [];

      private var _given:Array = [null, null, null];

      private var _panels:Dictionary = new Dictionary(true);

      private var _tables:Dictionary = new Dictionary(true);

      private var _loadings:Dictionary = new Dictionary(true);

      // vehicle icon -> [badge field, flags field]
      private var _fields:Dictionary = new Dictionary(true);

      // The names of the columns and the width each was drawn to, as Python
      // sends them: "<IMG .../>|32" per column, tab separated. Parsed once
      // per change rather than per screen per frame.
      private var _columnsText:String = null;

      private var _columns:Array = null;

      // Each side's figures, as Python works them out from the roster
      // (statistics/battle/averages.py). Only a screen with no team name of
      // its own draws these: the other two already have the average on
      // screen, one in the name and one moved out of it.
      private var _leftAverage:String = null;

      private var _rightAverage:String = null;

      // The screen a header was drawn into -> its fields. Keyed on the list
      // or the collection rather than on a team name, because the screens
      // this is for have no team name to key on.
      private var _headerFields:Dictionary = new Dictionary(true);

      // field -> the markup last set on it
      private var _html:Dictionary = new Dictionary(true);

      // field -> the alignment its text is laid out with. A row hanging off
      // its right edge is drawn right-aligned, so where its content ends is
      // the field's edge and not a width anybody had to work out.
      private var _align:Dictionary = new Dictionary(true);

      // team name field -> [the name left in it, the average taken out]
      private var _averages:Dictionary = new Dictionary(true);

      // team name field -> [badge field, average sign field]
      private var _averageFields:Dictionary = new Dictionary(true);

      private var _names:Dictionary = null;

      public function VehicleMarkers()
      {
         super();
      }

      private static function field(target:Object, name:String) : Object
      {
         try
         {
            return target[name];
         }
         catch(e:Error)
         {
         }
         return null;
      }

      // How many of the three kinds of screen the search has found. Drives the
      // rescan in TeamNamesHtml, and counts rather than answering yes/no: the
      // loading screen is the one that exists while this view is still
      // starting, so "found anything" was true from the first scan and stopped
      // the rescan before the players panel and the Tab table had ever been
      // built. The rescan then looked like it changed nothing, which is not
      // the same as there being nothing to find.
      public function found() : int
      {
         var count:int = 0;
         var key:Object = null;
         for(key in this._panels)
         {
            count++;
            break;
         }
         for(key in this._tables)
         {
            count++;
            break;
         }
         for(key in this._loadings)
         {
            count++;
            break;
         }
         return count;
      }

      public function inspect(target:Object) : void
      {
         if(field(target, "listLeft") != null && field(target, "listRight") != null)
         {
            this._panels[target] = true;
         }
         if(field(target, "vehicleIconCollection") != null)
         {
            this._tables[target] = true;
         }
         if(field(target, "vehicleIconsAlly") != null && field(target, "vehicleIconsEnemy") != null)
         {
            this._loadings[target] = true;
         }
      }

      // names: team name field -> [the text the client set, the text once
      // shown as HTML], kept by TeamNamesHtml, since a name already shown as
      // HTML no longer reads back its average's tag.
      public function update(markers:String, left:String, right:String, names:Dictionary,
                             panelHidden:Boolean = false, tabHidden:Boolean = false,
                             loadingHidden:Boolean = false, columns:String = null,
                             leftAverage:String = null, rightAverage:String = null) : void
      {
         this.readColumns(columns);
         this._leftAverage = leftAverage;
         this._rightAverage = rightAverage;
         var hiding:String = String(panelHidden) + String(tabHidden) + String(loadingHidden);
         if(hiding != this._hiding)
         {
            this._hiding = hiding;
            this._revision++;
         }
         this._names = names;
         this.read(markers, left, right);
         // No ids: every row's fields are hidden, as for a player with no rating.
         for(var panel:Object in this._panels)
         {
            this.drawList(field(panel, "listLeft") as DisplayObjectContainer, panelHidden ? [] : this._left, true);
            this.drawList(field(panel, "listRight") as DisplayObjectContainer, panelHidden ? [] : this._right, false);
         }
         for(var table:Object in this._tables)
         {
            this.drawTable(table, tabHidden);
         }
         for(var loading:Object in this._loadings)
         {
            this.drawIcons(field(loading, "vehicleIconsAlly"), loadingHidden ? [] : this._left, true);
            this.drawIcons(field(loading, "vehicleIconsEnemy"), loadingHidden ? [] : this._right, false);
         }
      }

      public function dispose() : void
      {
         for each(var owned:Dictionary in [this._fields, this._averageFields,
                                           this._headerFields])
         {
            for(var key:Object in owned)
            {
               for each(var shown:TextField in owned[key])
               {
                  if(shown.parent != null)
                  {
                     shown.parent.removeChild(shown);
                  }
               }
            }
         }
         for(var team:Object in this._averages)
         {
            // Give the name back its average, as the client set it.
            var name:TextField = team as TextField;
            if(name.text == this._averages[team][0])
            {
               name.htmlText = this._averages[team][0] + "  \u00d8 " +
                               VehicleMarkers.onlyFigures(this._averages[team][1]);
            }
         }
         this._averages = new Dictionary(true);
         this._averageFields = new Dictionary(true);
         this._fields = new Dictionary(true);
         this._html = new Dictionary(true);
         this._panels = new Dictionary(true);
         this._tables = new Dictionary(true);
         this._loadings = new Dictionary(true);
      }

      // The client's Scaleform has no JSON: markers come one vehicle a line,
      // "id TAB badge TAB badge width TAB flags TAB flags width", and orders
      // as comma separated ids.
      private function read(markers:String, left:String, right:String) : void
      {
         if(markers != this._given[0])
         {
            this._revision++;
            this._given[0] = markers;
            this._markers = {};
            for each(var line:String in (markers || "").split("\n"))
            {
               var parts:Array = line.split("\t");
               if(parts.length == 5)
               {
                  this._markers[parts[0]] = [parts[1], Number(parts[2]), parts[3], Number(parts[4])];
               }
            }
         }
         if(left != this._given[1])
         {
            this._revision++;
            this._given[1] = left;
            this._left = left ? left.split(",") : [];
         }
         if(right != this._given[2])
         {
            this._revision++;
            this._given[2] = right;
            this._right = right ? right.split(",") : [];
         }
      }

      private function drawList(list:DisplayObjectContainer, ids:Array, ally:Boolean) : void
      {
         var rows:DisplayObjectContainer = rowsOf(list);
         if(rows == null)
         {
            return;
         }
         // A row's place in the team is its place from the top: the list
         // sets each row at its index times the row height, whatever that
         // height is. Rows side by side are a layout whose order is not known.
         var found:Array = [];
         for(var i:int = 0; i < rows.numChildren; i++)
         {
            var row:DisplayObjectContainer = rows.getChildAt(i) as DisplayObjectContainer;
            var icon:DisplayObject = row != null ? field(row, "vehicleIcon") as DisplayObject : null;
            if(icon != null)
            {
               if(found.length > 0 && Math.round(row.x) != Math.round(found[0].row.x))
               {
                  return;
               }
               found.push({"row":row, "icon":icon});
            }
         }
         found.sort(function(a:Object, b:Object) : Number
         {
            return a.row.y - b.row.y;
         });
         var icons:Array = [];
         var rowIds:Array = [];
         var shown:Array = [];
         for(i = 0; i < found.length; i++)
         {
            icons.push(found[i].icon);
            rowIds.push(ids[i]);
            shown.push(found[i].row.visible && list.visible);
         }
         var column:Array = this.placeTeam(icons, rowIds, shown, ally, NaN);
         // The rows are sorted down the list, so the first is the top one.
         // `_left` is the ally team, which is the list drawn with ally true.
         this.placeHeader(list, icons.length > 0 ? icons[0] as DisplayObject : null,
                          column, ally, ally ? this._leftAverage : this._rightAverage);
      }

      // The list's child whose children are rows: the list also holds the
      // voice chat button, backgrounds and indicators, in no fixed order.
      private static function rowsOf(list:DisplayObjectContainer) : DisplayObjectContainer
      {
         if(list == null)
         {
            return null;
         }
         for(var i:int = 0; i < list.numChildren; i++)
         {
            var child:DisplayObjectContainer = list.getChildAt(i) as DisplayObjectContainer;
            if(child != null && child.numChildren > 0 && field(child.getChildAt(0), "vehicleIcon") != null)
            {
               return child;
            }
         }
         return null;
      }

      private function drawTable(table:Object, hidden:Boolean) : void
      {
         var icons:Object = field(table, "vehicleIconCollection");
         var count:int = icons != null ? int(icons.length) : 0;
         // Working the teams' middle out measures every icon, and the placing
         // that follows measures every neighbour of every row, so both wait
         // for something to move. The averages are placed either way: they
         // are two fields, and a team whose average is not placed loses it.
         var kept:Object = this._placed[table];
         if(this.settled(table, this.readingOf(icons, count)) && kept != null && kept.result != null)
         {
            this.placeAverages(table, kept.result.middle, kept.result.left, kept.result.right, hidden);
            return;
         }
         var middle:Number = 0;
         var placed:int = 0;
         for(var i:int = 0; i < count; i++)
         {
            var icon:DisplayObject = icons[i] as DisplayObject;
            if(icon != null && icon.parent != null)
            {
               middle += centre(icon);
               placed++;
            }
         }
         if(placed == 0)
         {
            return;
         }
         middle /= placed;
         // Each half keeps the collection's order, which is its rows' order.
         var lefts:Array = [];
         var rights:Array = [];
         for(i = 0; i < count; i++)
         {
            icon = icons[i] as DisplayObject;
            if(icon != null && icon.parent != null)
            {
               (centre(icon) < middle ? lefts : rights).push(icon);
            }
         }
         var leftColumn:Array = this.placeTeam(lefts, hidden ? [] : this._left, null, false, middle);
         var rightColumn:Array = this.placeTeam(rights, hidden ? [] : this._right, null, true, middle);
         if(this._placed[table] != null)
         {
            this._placed[table].result = {"middle":middle, "left":leftColumn, "right":rightColumn};
         }
         this.placeAverages(table, middle, leftColumn, rightColumn, hidden);
      }

      // Each team's average, moved from its name into its badge column.
      private function placeAverages(table:Object, middle:Number, leftColumn:Array, rightColumn:Array,
                                     hidden:Boolean) : void
      {
         for each(var name:String in ["team1TF", "team2TF"])
         {
            var team:TextField = field(table, name) as TextField;
            if(team != null && team.parent != null)
            {
               var left:Boolean = centre(team) < middle;
               this.placeAverage(team, left ? leftColumn : rightColumn, !left, hidden);
            }
         }
      }

      private static function centre(item:DisplayObject) : Number
      {
         var bounds:Rectangle = item.getBounds(item.parent);
         return item.parent.localToGlobal(new Point(bounds.x + bounds.width / 2, 0)).x;
      }

      // Moves a team's average out of its name into the team's badge column,
      // the average sign where the flags go. [edge, badges width], or null
      // while no player's markers are drawn, leaves the name as it is.
      // Hidden, the average is kept out of the name and not drawn.
      private function placeAverage(team:TextField, column:Array, rightwards:Boolean, hidden:Boolean) : void
      {
         var taken:Array = this._averages[team] as Array;
         if(taken == null || team.text != taken[0])
         {
            // New text from the client since: take its average, if any.
            taken = null;
            var set:String = team.text;
            var shown:Array = this._names != null ? this._names[team] as Array : null;
            if(set.indexOf("<IMG") < 0 && shown != null && set == shown[1])
            {
               set = shown[0];
            }
            var found:Object = AVERAGE.exec(set);
            if(found != null && WIDTH.test(found[2]))
            {
               taken = [found[1], found[2]];
            }
         }
         var fields:Array = this._averageFields[team] as Array;
         if(hidden)
         {
            if(taken != null)
            {
               if(team.text != taken[0])
               {
                  team.text = taken[0];
               }
               this._averages[team] = taken;
            }
            for each(var unshown:TextField in fields)
            {
               unshown.visible = false;
            }
            return;
         }
         if(taken == null || column == null)
         {
            if(taken == null)
            {
               delete this._averages[team];
            }
            else if(team.text == taken[0])
            {
               // No column any more: the average goes back after the name,
               // its figures alone. A column name only means something
               // standing over a column, and there is none.
               team.htmlText = taken[0] + "  \u00d8 " + VehicleMarkers.onlyFigures(taken[1]);
               delete this._averages[team];
            }
            else
            {
               // The name is not the one the average was taken out of, so it
               // cannot go back into it yet. What was taken is kept, or the
               // average would be lost for as long as that name stands.
               this._averages[team] = taken;
            }
            for each(var gone:TextField in fields)
            {
               gone.visible = false;
            }
            return;
         }
         if(team.text != taken[0])
         {
            team.text = taken[0];
         }
         this._averages[team] = taken;
         if(fields == null)
         {
            var sign:TextField = newField();
            sign.defaultTextFormat = team.getTextFormat();
            sign.text = "\u00d8";
            fields = [newField(), sign];
            this._averageFields[team] = fields;
         }
         var parent:DisplayObjectContainer = team.parent;
         for each(var tf:TextField in fields)
         {
            if(tf.parent != parent)
            {
               parent.addChild(tf);
            }
            tf.visible = team.visible;
         }
         // The figures, then a chip per column behind tabs (teams.py).
         var pieces:Array = String(taken[1]).split("\t");
         var figures:String = pieces[0];
         var bounds:Rectangle = team.getBounds(parent);
         var y:Number = Math.round(bounds.y + (bounds.height - HEIGHT) / 2) + IMAGE_RISE;
         var local:Number = parent.globalToLocal(new Point(column[0], 0)).x;
         var badgeWidth:Number = VehicleMarkers.markupWidth(figures);
         var signWidth:Number = fields[1].textWidth;
         var badgeX:Number = rightwards ? local + GAP : local - GAP - badgeWidth;
         var signX:Number = rightwards ? local + GAP + column[1] + SPACE : local - GAP - column[1] - SPACE - signWidth;
         this.setField(fields[0], rightwards ? figures : VehicleMarkers.mirrored(figures),
                       badgeWidth, badgeX, y);
         fields[1].width = signWidth + GUTTER * 2 + 2;
         fields[1].x = Math.round(signX - GUTTER);
         fields[1].y = Math.round(bounds.y + (bounds.height - fields[1].height) / 2);
         this.placeColumnNames(team, pieces, figures, badgeX, y, rightwards);
      }

      // The chips that name the columns, standing over the team's own
      // figures, which is the row they sit directly above.
      //
      // Each chip is centred on the badge it names, and the badges' widths
      // are read out of the markup rather than assumed: a rating is four
      // digits wide, a win rate is four or five, a battle count is one to
      // four, so a header laid out on anything but the real widths slides
      // off its columns on half the rows.
      //
      // One chip per figure or none at all. Pairing them by position is
      // what makes the header mean anything, and a header one column out is
      // worse than no header: it does not look wrong, it looks like an
      // answer.
      private function placeColumnNames(team:TextField, pieces:Array, figures:String,
                                        badgeX:Number, badgeY:Number,
                                        rightwards:Boolean) : void
      {
         var fields:Array = this._averageFields[team] as Array;
         var names:Array = pieces.slice(1);
         if(!rightwards)
         {
            names.reverse();
         }
         var widths:Array = [];
         var found:Object = null;
         WIDTHS.lastIndex = 0;
         while((found = WIDTHS.exec(figures)) != null)
         {
            widths.push(Number(found[1]));
         }
         // The columns Python named, with the widths the rows were drawn to.
         // Preferred over the average's own: the average is one row of three
         // figures drawn beside thirty, and a name centred on it is centred
         // on something that merely sits near the column it names.
         if(this._columns != null && this._columns.length == names.length)
         {
            widths = [];
            for each(var told:Object in this._columns)
            {
               widths.push(Number(told.width));
            }
            if(!rightwards)
            {
               widths.reverse();
            }
         }
         else if(!rightwards)
         {
            widths.reverse();
         }
         var wanted:int = names.length == widths.length ? names.length : 0;
         var parent:DisplayObjectContainer = team.parent;
         // Scaleform lines an inline image up by its BOTTOM edge, so where a
         // chip's own field has to sit depends on the badge's height and not
         // on the chip's: both images rest on the same baseline inside their
         // field, and lifting the field by the badge's height puts the chip
         // exactly one gap above the badge whatever the chip measures.
         var row:Number = VehicleMarkers.markupHeight(figures);
         var top:Number = Math.round(badgeY - row - CAPTION_GAP);
         var at:Number = badgeX;
         for(var i:int = 0; i < wanted; i++)
         {
            var tf:TextField = fields[CAPTION_FIELD + i] as TextField;
            if(tf == null)
            {
               tf = newField();
               fields[CAPTION_FIELD + i] = tf;
            }
            if(tf.parent != parent)
            {
               parent.addChild(tf);
            }
            tf.visible = team.visible;
            var chipWidth:Number = VehicleMarkers.markupWidth(names[i]);
            this.setField(tf, names[i], chipWidth,
                          at + (Number(widths[i]) - chipWidth) / 2, top);
            at += Number(widths[i]) + BADGE_GAP;
         }
         // Anything left from a header that was longer a moment ago.
         for(var spare:int = CAPTION_FIELD + wanted; spare < fields.length; spare++)
         {
            if(fields[spare] is TextField)
            {
               TextField(fields[spare]).visible = false;
            }
         }
      }

      // An average's figures, without the column names behind the tabs.
      public static function onlyFigures(markup:String) : String
      {
         return String(markup).split("\t")[0];
      }

      /**
       * The same slots in the opposite order, for the side whose columns run
       * the other way.
       *
       * A row is mirrored as a BLOCK by `placeRow`, which is not the same as
       * being mirrored: inside the block the slots kept their order, so the
       * rating sat against the vehicle icon on one side and at the far end
       * on the other, with the battle count against the icon instead. Two
       * screens of the same battle disagreed about which figure matters
       * most, and the words that stand in for a rating went wherever their
       * column had gone.
       *
       * By SLOT, not by image. A slot is a badge, or the coloured text a
       * figure falls back to when no badge can be drawn for it, or the bare
       * digits left when even that has no colour -- and a row can hold both
       * at once, since a rating out of the scales' range falls back while
       * the win rate beside it still draws. Reversing the images alone left
       * such a row in the ally order underneath mirrored captions: every
       * figure under the wrong name.
       *
       * The FIGURES of a row, never the whole of it. A row's flags are a
       * group whose order is the site's, not a column's: reversed with
       * everything else they came out back to front, with a space opened
       * between two images that are drawn touching. `placeRow` holds the
       * two groups apart, which is how they arrive.
       */
      private static function mirrored(markup:String) : String
      {
         if(markup == null || markup.length == 0)
         {
            return markup;
         }
         SLOTS.lastIndex = 0;
         var found:Array = String(markup).match(SLOTS);
         if(found == null || found.length < 2)
         {
            return markup;
         }
         found.reverse();
         return found.join(" ");
      }

      private static function markupHeight(markup:String) : Number
      {
         HEIGHTS.lastIndex = 0;
         var found:Object = HEIGHTS.exec(markup);
         return found != null ? Number(found[1]) : 0;
      }

      // Every badge in a piece of markup, plus the gaps between them.
      private static function markupWidth(markup:String) : Number
      {
         var total:Number = 0;
         var count:int = 0;
         var found:Object = null;
         WIDTHS.lastIndex = 0;
         while((found = WIDTHS.exec(markup)) != null)
         {
            total += Number(found[1]);
            count++;
         }
         return total + (count > 1 ? (count - 1) * BADGE_GAP : 0);
      }

      // Whether this node and every ancestor of it is shown.
      //
      // `drawList` knows each row's visibility and hands it to `placeTeam`,
      // which skips what is hidden. `drawIcons` had nothing of the sort and
      // passed null, meaning "every one of them shows" -- true of the
      // loading screen while it is up, and false for the whole battle after
      // it goes away, which is the part that was never checked.
      private static function shownThrough(node:DisplayObject) : Boolean
      {
         for(var at:DisplayObject = node; at != null; at = at.parent)
         {
            if(!at.visible)
            {
               return false;
            }
         }
         return true;
      }

      private function drawIcons(icons:Object, ids:Array, ally:Boolean) : void
      {
         var count:int = icons != null ? int(icons.length) : 0;
         // Nothing is placed into a screen nobody can see. Placing a team
         // measures every neighbour of every row, thirty of them, and
         // `RESTING_MS` has it done again four times a second however still
         // the screen is: measured at 45 long frames every ten seconds in a
         // battle whose loading screen went away a minute earlier, against 8
         // for every other surface of this mod put together.
         //
         // Walking up to the stage is a handful of property reads, and it is
         // done twice a frame, where what it skips is sixty measurements.
         var first:DisplayObject = count > 0 ? icons[0] as DisplayObject : null;
         if(first == null || first.stage == null || !shownThrough(first))
         {
            return;
         }
         if(icons != null && this.settled(icons, this.readingOf(icons, count) + (ally ? 0.5 : 0)))
         {
            return;
         }
         var team:Array = [];
         for(var i:int = 0; i < count; i++)
         {
            team.push(icons[i]);
         }
         var column:Array = this.placeTeam(team, ids, null, ally, NaN);
         // No average: this screen's is written in the team name the client
         // set, where it already shows. Drawing it here would show it twice.
         this.placeHeader(icons, first, column, ally, null);
      }

      // "<IMG .../>|32" per column, tab separated. All of them or none: the
      // names are paired with the columns by position, so one that could not
      // be read would put every name after it over its neighbour.
      private function readColumns(text:String) : void
      {
         if(text == this._columnsText)
         {
            return;
         }
         this._columnsText = text;
         this._columns = null;
         if(text == null || text.length == 0)
         {
            return;
         }
         var out:Array = [];
         for each(var piece:String in text.split("\t"))
         {
            var cut:int = piece.lastIndexOf("|");
            if(cut < 0)
            {
               return;
            }
            var width:Number = Number(piece.substring(cut + 1));
            if(!(width > 0))
            {
               return;
            }
            out.push({"html":piece.substring(0, cut), "width":width});
         }
         this._columns = out.length > 0 ? out : null;
      }

      // The names of the columns, standing over the rows they name.
      //
      // `placeColumnNames` does this for the Tab, off the team average it
      // moved into the column. A players panel has no team name to carry an
      // average and a loading screen leaves its own written in the name, so
      // those two had columns and no names for them. The names come from
      // Python here instead, with the widths the rows were drawn to, which
      // is the only measurement that can put a name over its own column.
      private function placeHeader(key:Object, top:DisplayObject, column:Array,
                                   ally:Boolean, average:String) : void
      {
         var fields:Array = this._headerFields[key] as Array;
         var spare:int = 0;
         if(this._columns == null || column == null || top == null || top.parent == null)
         {
            if(fields != null)
            {
               for(spare = 0; spare < fields.length; spare++)
               {
                  if(fields[spare] is TextField)
                  {
                     TextField(fields[spare]).visible = false;
                  }
               }
            }
            return;
         }
         var parent:DisplayObjectContainer = top.parent;
         var bounds:Rectangle = top.getBounds(parent);
         var local:Number = parent.globalToLocal(new Point(Number(column[0]), 0)).x;
         var at:Number = ally ? local + GAP : local - GAP - Number(column[1]);
         // Lifted by the ROW's height and not the chip's, for the reason
         // `placeColumnNames` gives: Scaleform rests an inline image on its
         // field's baseline, so both sit on the same one inside their field.
         var row:Number = Math.round(bounds.y + (bounds.height - HEIGHT) / 2) + IMAGE_RISE;
         // The average takes the band directly over the rows and the names
         // go above it, so the names sit over the figures they name whether
         // those figures are a side's or a player's.
         //
         // The names' own band is as tall as a CHIP and not as a badge. A
         // chip is 10px where a badge is 12, and two bands measured on the
         // taller of the two lift the whole header off the list by more than
         // anything in it needs: this is the HUD's narrowest surface and the
         // header is already two rows' worth of it.
         var band:Number = Math.round(row - HEIGHT - CAPTION_GAP);
         var tall:Number = VehicleMarkers.markupHeight(String(this._columns[0].html));
         if(!(tall > 0))
         {
            tall = HEIGHT;
         }
         var line:Number = average ? Math.round(band - tall - CAPTION_GAP) : band;
         if(fields == null)
         {
            fields = [];
            this._headerFields[key] = fields;
         }
         // The average is one field of its own, drawn like a row: the first
         // slot of `fields` is kept for it so the names keep their places.
         var figures:TextField = fields[AVERAGE_FIELD] as TextField;
         if(figures == null)
         {
            figures = newField();
            fields[AVERAGE_FIELD] = figures;
         }
         if(figures.parent != parent)
         {
            parent.addChild(figures);
         }
         figures.visible = Boolean(average);
         if(average)
         {
            var side:String = ally ? average : VehicleMarkers.mirrored(average);
            this.setField(figures, side, VehicleMarkers.markupWidth(side),
                          ally ? local + GAP
                               : local - GAP - VehicleMarkers.markupWidth(side),
                          band);
         }
         // The names run the way their columns run.
         var order:Array = this._columns.concat();
         if(!ally)
         {
            order.reverse();
         }
         for(var i:int = 0; i < order.length; i++)
         {
            var tf:TextField = fields[NAME_FIELD + i] as TextField;
            if(tf == null)
            {
               tf = newField();
               fields[NAME_FIELD + i] = tf;
            }
            if(tf.parent != parent)
            {
               parent.addChild(tf);
            }
            tf.visible = true;
            var html:String = String(order[i].html);
            var chip:Number = VehicleMarkers.markupWidth(html);
            this.setField(tf, html, chip,
                          at + (Number(order[i].width) - chip) / 2, line);
            at += Number(order[i].width) + BADGE_GAP;
         }
         for(spare = NAME_FIELD + this._columns.length; spare < fields.length; spare++)
         {
            if(fields[spare] is TextField)
            {
               TextField(fields[spare]).visible = false;
            }
         }
      }

      // One team's icons, the ids of their rows in the same order, and
      // whether each row shows (null: all of them). Markers go right of the
      // icons when ally, else left; beside them, or with the middle of the
      // screen given, outside the team's rows. Returns [edge, badges width]
      // of the columns drawn, or null when none is.
      private function placeTeam(icons:Array, ids:Array, shown:Array, ally:Boolean, middle:Number) : Array
      {
         // Placing a team is expensive: an edge measures every neighbour of
         // every row, and a screen has thirty of them. Where the icons sit is
         // cheap to read, so a placement stands while that reading holds, and
         // is done again every RESTING_MS anyway, since a neighbour's text can
         // grow without anything having moved.
         var key:Object = icons.length > 0 ? icons[0] : null;
         var reading:Number = this.readingOf(icons, icons.length) + (ally ? 0.5 : 0) +
                              (isNaN(middle) ? 0 : Math.round(middle));
         if(this.settled(key, reading))
         {
            return this._placed[key].result as Array;
         }
         var edge:Number = NaN;
         var badges:Number = 0;
         var drawn:Array = [];
         for(var i:int = 0; i < icons.length; i++)
         {
            var icon:DisplayObject = icons[i] as DisplayObject;
            if(icon == null || icon.parent == null)
            {
               continue;
            }
            var id:* = ids[i];
            var marker:Array = id != null ? this._markers[String(id)] as Array : null;
            var visible:Boolean = marker != null && icon.visible && (shown == null || shown[i]);
            var fields:Array = this.fieldsFor(icon, marker != null);
            if(fields == null)
            {
               continue;
            }
            for each(var tf:TextField in fields)
            {
               tf.visible = visible;
            }
            if(!visible)
            {
               continue;
            }
            // The outer edge in stage space, where rows of one team compare.
            var parent:DisplayObjectContainer = icon.parent;
            var bounds:Rectangle = icon.getBounds(parent);
            var global:Number = parent.localToGlobal(new Point(this.edge(parent, icon, bounds, ally, middle), 0)).x;
            edge = isNaN(edge) ? global : (ally ? Math.max(edge, global) : Math.min(edge, global));
            badges = Math.max(badges, Number(marker[1]));
            drawn.push([icon, marker, fields, bounds]);
         }
         for each(var item:Array in drawn)
         {
            this.placeRow(item[0], item[1], item[2], item[3], edge, badges, ally);
         }
         var result:Array = drawn.length > 0 ? [edge, badges] : null;
         if(key != null)
         {
            this._placed[key].result = result;
         }
         return result;
      }

      // How long a placement stands when nothing has moved, in milliseconds.
      private static const RESTING_MS:int = 250;

      // Where a row of things sits, as one number, from properties that cost
      // nothing to read: no bounds are measured, no text is laid out.
      private function readingOf(nodes:Object, count:int) : Number
      {
         var reading:Number = this._revision * 1000003 + count * 1009;
         for(var i:int = 0; i < count; i++)
         {
            var node:DisplayObject = nodes[i] as DisplayObject;
            if(node == null)
            {
               reading += (i + 1) * 3;
               continue;
            }
            var owner:DisplayObjectContainer = node.parent;
            reading += (i + 1) * (node.x + node.y * 7 + (node.visible ? 3 : 0));
            if(owner == null)
            {
               continue;
            }
            reading += owner.y * 13 + owner.numChildren * 17 + (owner.visible ? 5 : 0);
            // The neighbours too, and whether each shows: the columns start
            // past the farthest one, so one appearing without anything moving
            // -- a spotted indicator, a ping -- must place the row again.
            // Only where they are and whether they show is read, which costs
            // nothing; their bounds are what the placing itself measures.
            for(var j:int = 0; j < owner.numChildren; j++)
            {
               var neighbour:DisplayObject = owner.getChildAt(j);
               if(neighbour.name == NAME)
               {
                  continue;
               }
               reading += (j + 1) * (neighbour.x + (neighbour.visible ? 2 : 0));
            }
         }
         return reading;
      }

      // Whether this screen can be left as it is: nothing has moved since it
      // was placed, and it was placed recently enough.
      private function settled(key:Object, reading:Number) : Boolean
      {
         if(key == null)
         {
            return false;
         }
         var kept:Object = this._placed[key];
         var now:int = getTimer();
         if(kept != null && kept.reading == reading && now - kept.when < RESTING_MS)
         {
            return true;
         }
         this._placed[key] = {"reading":reading, "when":now, "result":kept != null ? kept.result : null};
         return false;
      }

      // icons[0] -> the reading it was placed on, when, and what it gave.
      private var _placed:Dictionary = new Dictionary(true);

      // Changes whenever what is drawn changes, not only where: new markup,
      // another order, or a screen hidden or shown.
      private var _revision:int = 0;

      private var _hiding:String = "";

      private function fieldsFor(icon:DisplayObject, create:Boolean) : Array
      {
         var fields:Array = this._fields[icon] as Array;
         if(fields == null)
         {
            if(!create)
            {
               return null;
            }
            fields = [newField(), newField()];
            this._fields[icon] = fields;
         }
         for each(var tf:TextField in fields)
         {
            if(tf.parent != icon.parent)
            {
               icon.parent.addChild(tf);
            }
         }
         return fields;
      }

      private static function newField() : TextField
      {
         var tf:TextField = new TextField();
         tf.selectable = false;
         tf.mouseEnabled = false;
         tf.multiline = false;
         tf.wordWrap = false;
         tf.height = HEIGHT;
         tf.name = NAME;
         return tf;
      }

      private function placeRow(icon:DisplayObject, marker:Array, fields:Array, bounds:Rectangle,
                                edge:Number, badges:Number, ally:Boolean) : void
      {
         var parent:DisplayObjectContainer = icon.parent;
         var local:Number = parent.globalToLocal(new Point(edge, 0)).x;
         var y:Number = Math.round(bounds.y + (bounds.height - HEIGHT) / 2) + IMAGE_RISE;
         var badgeWidth:Number = marker[1];
         var flagsWidth:Number = marker[3];
         // ONE field, badges and flags together.
         //
         // They were two, and the price of two was an offset to measure
         // between them: given the same y their images did not land on the
         // same line, and `imageDrop` read the difference back off the
         // result. It read 0 and the flags sat 2px above the badges, on
         // every row, measured in the client on 2026-12-21. Two goes at
         // making that measurement right changed nothing, which is two more
         // than a measurement nobody can explain is worth.
         //
         // In one field there is no offset to get right: one line, one
         // baseline, the images where Flash puts them. The gap between the
         // groups is the one space the markup already carries between two
         // images, which is the same SPACE the two fields were held apart
         // by.
         //
         // It rests on every row being padded to the width of the columns
         // before it arrives, which is `Drawing._row`'s job and is true of
         // all of them since the row for a player the server will not name
         // stopped being the exception. A row narrower than its column
         // would carry its flags in by the difference.
         // The ally row reads outwards from the icon: figures first, in
         // column order, then the flags furthest away. The enemy row ends at
         // the icon, so the same reading outwards is the same string
         // backwards -- the flags first, then the figures in the opposite
         // order, with the rating against the icon on both sides. The flag
         // group travels whole either way, and stays in the site's order,
         // because text reads one way whichever side of the screen it is on.
         var figures:String = ally ? String(marker[0])
                                   : VehicleMarkers.mirrored(String(marker[0]));
         var whole:String = figures;
         if(flagsWidth > 0)
         {
            whole = ally ? figures + " " + String(marker[2])
                         : String(marker[2]) + " " + figures;
         }
         var wide:Number = badgeWidth + (flagsWidth > 0 ? SPACE + flagsWidth : 0);
         // Room to spare, and the row anchored by the edge it belongs to.
         //
         // `wide` is Python's measure, and Python counts a space as 4px
         // while the font here counts it as whatever it counts it as. One
         // field holds three of those spaces -- the badges' own, the one
         // between the groups, the flags' own -- so the error adds up where
         // two fields each absorbed their own, and the end of the row was
         // clipped off at the field's edge.
         //
         // A field wider than its content clips nothing, which leaves only
         // where the content sits inside it. The ally side reads from the
         // icon outwards and starts at its left edge. The enemy side ends at
         // the icon, so its text is laid out RIGHT-aligned and ends at the
         // field's right edge: not a width to predict, and not a width to
         // measure and then have to match the header to.
         var room:Number = wide + ROOM;
         this.setField(fields[0], whole,
                       room, ally ? local + GAP : local - GAP - room - SLACK, y,
                       ally ? TextFormatAlign.LEFT : TextFormatAlign.RIGHT);
         fields[1].visible = false;
      }

      private function setField(tf:TextField, html:String, width:Number, x:Number, y:Number,
                                align:String = null) : void
      {
         if(!html)
         {
            tf.visible = false;
            return;
         }
         // Set BEFORE the text, and the text set again when it changes: a
         // format applied after the fact is applied to what is already laid
         // out, and this one decides the layout.
         var wanted:String = align != null ? align : TextFormatAlign.LEFT;
         if(this._align[tf] != wanted)
         {
            var format:TextFormat = tf.defaultTextFormat;
            format.align = wanted;
            tf.defaultTextFormat = format;
            this._align[tf] = wanted;
            delete this._html[tf];
         }
         if(this._html[tf] != html)
         {
            tf.htmlText = html;
            // htmlText reads back rewritten, so what was set is kept aside.
            this._html[tf] = html;
         }
         tf.width = width + GUTTER * 2 + SLACK;
         tf.x = Math.round(x - GUTTER);
         tf.y = y;
      }

      // Where a field's text is drawn, in its parent's space, or null when empty.
      private static function textBounds(text:TextField, box:Rectangle) : Rectangle
      {
         if(text.text == null || text.text.length == 0)
         {
            return null;
         }
         var width:Number = Math.min(text.textWidth + 4, box.width);
         var align:String = text.getTextFormat().align;
         var left:Number = box.left;
         if(align == TextFormatAlign.RIGHT)
         {
            left = box.right - width;
         }
         else if(align == TextFormatAlign.CENTER)
         {
            left = box.left + (box.width - width) / 2;
         }
         return new Rectangle(left, box.top, width, box.height);
      }

      // The outer edge of the icon and of every visible neighbour beyond it,
      // on the markers' side and across the icon's middle. With the middle of
      // the screen given, every neighbour on the icon's half counts: the edge
      // of the whole row.
      private function edge(parent:DisplayObjectContainer, icon:DisplayObject, bounds:Rectangle, ally:Boolean, screenMiddle:Number) : Number
      {
         var edge:Number = ally ? bounds.right : bounds.left;
         var middle:Number = bounds.y + bounds.height / 2;
         var half:Number = isNaN(screenMiddle) ? NaN : parent.globalToLocal(new Point(screenMiddle, 0)).x;
         for(var i:int = 0; i < parent.numChildren; i++)
         {
            var child:DisplayObject = parent.getChildAt(i);
            if(child == icon || !child.visible || child.alpha == 0 || child.name == NAME || BACKGROUND.test(child.name))
            {
               continue;
            }
            var other:Rectangle = child.getBounds(parent);
            if(other.width <= 0 || other.width > MAX_NEIGHBOUR_WIDTH || other.top > middle || other.bottom < middle)
            {
               continue;
            }
            var text:TextField = child as TextField;
            if(text != null)
            {
               // A text field is often wider than its text and set over the
               // icon, so only the text itself counts, wherever it starts.
               other = textBounds(text, other);
               if(other == null)
               {
                  continue;
               }
            }
            if(!isNaN(half))
            {
               var side:Number = other.x + other.width / 2;
               if(ally && side > half && other.right > edge)
               {
                  edge = other.right;
               }
               else if(!ally && side < half && other.left < edge)
               {
                  edge = other.left;
               }
            }
            else if(text != null)
            {
               if(ally && other.right > edge)
               {
                  edge = other.right;
               }
               else if(!ally && other.left < edge)
               {
                  edge = other.left;
               }
            }
            else if(ally && other.left >= bounds.right - 2 && other.right > edge)
            {
               edge = other.right;
            }
            else if(!ally && other.right <= bounds.left + 2 && other.left < edge)
            {
               edge = other.left;
            }
         }
         return edge;
      }
   }
}
