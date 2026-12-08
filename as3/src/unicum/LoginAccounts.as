package unicum
{
   import flash.display.DisplayObject;
   import flash.display.DisplayObjectContainer;
   import flash.display.Sprite;
   import flash.events.Event;
   import flash.text.TextField;
   import flash.text.TextFieldAutoSize;
   import flash.text.TextFormat;
   import flash.text.TextFormatAlign;
   import flash.utils.Dictionary;
   import flash.utils.getQualifiedClassName;
   import net.wg.gui.components.controls.DropdownMenu;
   import scaleform.clik.data.DataProvider;
   import scaleform.clik.events.ListEvent;

   // The account selector on the login screen: a second dropdown under the
   // server one, in the client's own e-mail form.
   //
   // WHY HERE AND NOT IN A WINDOW OF OUR OWN
   //
   // Because the player asked for a selector in the form, and a window can
   // only ever sit beside one. This is the client's own DropdownMenu, with
   // the client's skins, added to the client's own form -- the same manoeuvre
   // MembersSection already makes on the skirmish room's members list, in the
   // same Scaleform app. The login screen IS that app: the client has two,
   // `scaleform/lobby` and `scaleform/battle`, and the form is a view of the
   // first.
   //
   // THE E-MAIL FORM ONLY
   //
   // The client swaps two forms into one stack: the Game Center card
   // (FilledLoginForm) and the e-mail form (SimpleForm). This selector belongs
   // to the e-mail form ALONE -- the mockup puts no "Compte" selector on the
   // Game Center card. So `accepts` takes the form that has a password box
   // (`pass`) and NOT the card's `changeAccount` button, the same test
   // LoginGcReturn makes for the opposite button. Without it the row drew on
   // the Game Center card too, under its "Account:" line, which read as a
   // selector the player never asked for there.
   //
   // THE LAYOUT, AS THE MOCKUP DRAWS IT
   //
   //   Serveur         (native server dropdown)
   //   Compte          this selector, ALWAYS on its own line under the server
   //   E-mail          the native login box, SHOWN ONLY when "Other account..."
   //                   is chosen, on its own line under the selector
   //   Mot de passe    (native)
   //   ...
   //
   // By default the e-mail line is collapsed and the selector sits on it, so
   // the form reads Serveur / Compte / Mot de passe. Choosing "Other
   // account..." opens the e-mail line: the selector stays put and the e-mail
   // box, the password, the remember tick and the submit button all move DOWN
   // one line to make room. Everything below is put back the moment another
   // row is chosen. The positions are measured from the form's OWN spacing
   // (the gap between its native e-mail and password lines), and only while
   // nothing is shifted, so the shift can never accumulate.
   //
   // WHAT PYTHON DECIDES
   //
   // The rows, which one is "Other account..." (`accountOther`, matched by
   // value so the row may sit anywhere in the list), the chosen row, and the
   // placement nudge. A changed AS3 class only reaches a client that restarts
   // (core/views.py), while Python reloads on save, so every number that might
   // want tuning arrives as a property and nothing is measured twice from a
   // rebuild.
   public class LoginAccounts
   {
      private static const MAX_DEPTH:int = 16;

      private static const DEFAULT_GAP:int = 6;

      private static const LABEL_GAP:int = 8;

      private static const MENU_MARGIN:int = 28;

      //: "dbid<tab>label" a line, from Python. A tab, because a label is a
      //: nickname and a nickname may hold anything but that.
      public var accountLines:String = "";

      //: The dbid of the row to show as chosen, from Python. "" means none is
      //: chosen, and the selector shows no row (selectedIndex -1).
      public var accountChosen:String = "";

      //: The dbid of the "Other account..." row, from Python. The e-mail line
      //: opens only when THIS is the chosen row, matched by value so Python is
      //: free to put the row wherever it likes (the mockup puts it last).
      public var accountOther:String = "";

      public var accountsEnabled:Boolean = true;

      //: "dx,dy,width" from Python, each optional. dx and dy move the row
      //: from under the server dropdown, width 0 copies the server
      //: dropdown's. Here so placement can be fixed without a rebuild.
      public var accountPlacement:String = "";

      private var _host:Sprite;

      private var _form:Sprite = null;

      private var _anchor:DisplayObject = null;

      //: The form's own e-mail box -- the line the selector stands on, and the
      //: line that opens below it for "Other account...". `login` under its
      //: `loginTF` label. Hidden while a stored account (or none) is chosen,
      //: shown on its own line when the player asks to type one in.
      private var _theirRow:DisplayObject = null;

      private var _theirLabel:DisplayObject = null;

      //: The form's own fields that sit BELOW the e-mail line and move down
      //: with it when the e-mail line opens: password box and its label, the
      //: remember tick, and the submit button. `_below[0]` is the password
      //: box, so the line step is read from it. Whatever is null on this form
      //: is simply left out. The "Create account" and "Unable to login" links
      //: (registerLink, recoveryLink) are deliberately NOT here: they are not
      //: part of the e-mail/password stack, and moving them down a line read
      //: as the whole corner of the form shifting.
      private var _below:Array = [];

      //: Each native field's y measured as an offset from the server, taken
      //: ONLY while nothing is shifted. The shift reads from these, so the
      //: form moving (updateFormPosition) does not matter -- the offsets are
      //: relative -- and the shift can never pile onto itself.
      private var _nativeDy:Dictionary = new Dictionary(true);

      //: Whether the e-mail line is open, decided in `fill` and read by
      //: `layout` and `place` in the same frame.
      private var _other:Boolean = false;

      //: Whether there is no selector at all, so the client's own e-mail line
      //: is the only way in and must be left exactly as the client drew it.
      //:
      //: Not the same thing as the line being open. Open means WE opened it,
      //: under a selector, shifted down a line to make room. This means there
      //: is nothing of ours on that line and nothing to make room for.
      private var _native:Boolean = false;

      //: Whether the last `layout` applied a non-zero shift. The native offsets
      //: are measured only while this is false AND the line is collapsed, so
      //: the frame that collapses the line -- where the fields are still
      //: physically shifted, because `moveTo` puts them back later in the same
      //: call -- never records a shifted position as native, and the shift can
      //: never pile onto itself (switching Other/stored back and forth once
      //: walked the whole form down a line each time).
      private var _shifted:Boolean = false;

      //: How wide the open menu has to be for the longest row, measured from
      //: the rows themselves rather than guessed: a nickname is as long as a
      //: nickname is, and an e-mail after it came back cut in half.
      private var _menuWidth:Number = 0;

      private var _dropdown:DropdownMenu = null;

      private var _label:TextField = null;

      private var _ids:Array = [];

      private var _shown:String = "";

      //: What the label beside the row says, from Python, so the client's
      //: own word for it is used and translated rather than one of ours.
      private var _labelText:String = "";

      private var _picked:String = "";

      private var _quiet:Boolean = false;

      private var _searched:Dictionary = new Dictionary(true);

      private var _note:String = "no login form seen yet";

      public function LoginAccounts(host:Sprite)
      {
         this._host = host;
         App.stage.addEventListener(Event.ADDED, this.onAdded, true, 0, true);
         host.addEventListener(Event.ENTER_FRAME, this.onFrame);
         // A form already up when this view loads, which is every start: the
         // view is in the app before the form, but a reload of the SWF is not.
         this.search(App.stage, 0);
      }

      // Look for the form again, forgetting everything looked at before.
      // Called by Python while the login screen is up and this has found
      // nothing: the ADDED event fires before the form's own components are
      // built, so the one sweep it triggers can walk past a form whose server
      // dropdown is still null, and `_searched` would make sure it was never
      // looked at again. Python is the half that knows the screen is up.
      public function look() : void
      {
         if(this._form != null)
         {
            return;
         }
         this._searched = new Dictionary(true);
         this.search(App.stage, 0);
      }

      // The dbid the player picked since Python last asked, or "". A call and
      // not a property, because the proxy Python holds this view by reads a
      // property once and answers from that copy ever after.
      public function takePick() : String
      {
         var picked:String = this._picked;
         this._picked = "";
         return picked;
      }

      // What this found, for Python to log: the form, the e-mail line, what
      // the row was put under, and where it ended up.
      public function report() : String
      {
         if(this._form == null)
         {
            return this._note + ", stage holds " + this.tree(App.stage, 2);
         }
         var where:String = this._dropdown == null
            ? "no dropdown"
            : "row at " + int(this._dropdown.x) + "," + int(this._dropdown.y)
              + " size " + int(this._dropdown.width) + "x" + int(this._dropdown.height);
         var theirs:String = ", e-mail line " + name(this._theirLabel) + "/" + name(this._theirRow)
            + (this._other ? " open" : this._native ? " native" : " collapsed");
         return "form " + name(this._form) + theirs + ", under " + name(this._anchor)
            + " at " + int(this._anchor.x) + "," + int(this._anchor.y)
            + " size " + int(this._anchor.width) + "x" + int(this._anchor.height)
            + ", " + where + ", " + this._ids.length + " accounts"
            + ", parent " + name(this._dropdown == null ? null : this._dropdown.parent);
      }

      public function dispose() : void
      {
         App.stage.removeEventListener(Event.ADDED, this.onAdded, true);
         this._host.removeEventListener(Event.ENTER_FRAME, this.onFrame);
         this.give();
         this._searched = new Dictionary(true);
      }

      // Class names, a couple of levels down, for the report above.
      private function tree(target:Object, depth:int) : String
      {
         var container:DisplayObjectContainer = target as DisplayObjectContainer;
         if(container == null || depth <= 0)
         {
            return name(target);
         }
         var kids:Array = [];
         for(var i:int = 0; i < container.numChildren && i < 12; i++)
         {
            kids.push(this.tree(container.getChildAt(i), depth - 1));
         }
         return name(target) + "(" + kids.join(" ") + ")";
      }

      // Whether a thing is off screen: gone from the stage, or under something
      // switched off. `stage == null` alone is not enough: LoginViewStack
      // HIDES the form it is leaving rather than removing it, so a row that
      // went only by the first test stayed with a hidden form.
      private static function hidden(target:DisplayObject) : Boolean
      {
         if(target == null || target.stage == null)
         {
            return true;
         }
         var walk:DisplayObject = target;
         while(walk != null)
         {
            if(!walk.visible)
            {
               return true;
            }
            walk = walk.parent;
         }
         return false;
      }

      private static function name(target:Object) : String
      {
         if(target == null)
         {
            return "none";
         }
         var full:String = getQualifiedClassName(target);
         var cut:int = full.lastIndexOf(":");
         return cut < 0 ? full : full.substring(cut + 1);
      }

      private static function field(target:Object, key:String) : Object
      {
         try
         {
            return target[key];
         }
         catch(error:Error)
         {
         }
         return null;
      }

      // The e-mail form: a Sprite with a server dropdown, a submit, and a
      // password box (`pass`), and NOT the Game Center card's `changeAccount`
      // button. See the class comment: the selector is the e-mail form's.
      private static function accepts(target:Object) : Boolean
      {
         return target is Sprite
            && !hidden(DisplayObject(target))
            && field(target, "server") is DisplayObject
            && field(target, "submit") is DisplayObject
            && field(target, "pass") is DisplayObject
            && !(field(target, "changeAccount") is DisplayObject);
      }

      private function onAdded(event:Event) : void
      {
         this.search(event.target, 0);
      }

      private function search(target:Object, depth:int) : void
      {
         if(target == null || this._form != null || this._searched[target])
         {
            return;
         }
         this._searched[target] = true;
         if(accepts(target))
         {
            this.take(Sprite(target));
            return;
         }
         // How far the sweep got, for the report to say when it ends with
         // nothing: the page is the one thing on the way to the form that
         // nothing else on the login screen has.
         var stack:Object = field(target, "loginViewStack");
         if(stack != null)
         {
            this._note = "the login page is there (" + name(target)
               + "), its stack holds " + name(field(stack, "currentView"))
               + ", but no form answered";
         }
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

      private function take(form:Sprite) : void
      {
         this._anchor = DisplayObject(field(form, "server"));
         var where:DisplayObjectContainer = this._anchor.parent;
         if(where == null)
         {
            this._note = "the server dropdown is in nothing";
            return;
         }
         this._form = form;
         this.takeTheirRow(form);
         this.takeBelow(form);
         this._nativeDy = new Dictionary(true);
         this._dropdown = App.utils.classFactory.getComponent("DropdownMenuUI", DropdownMenu) as DropdownMenu;
         this._dropdown.dropdown = "DropdownMenu_ScrollingList";
         this._dropdown.itemRenderer = "DropDownListItemRendererSound";
         this._dropdown.menuRowsFixed = false;
         this._dropdown.addEventListener(ListEvent.INDEX_CHANGE, this.onIndexChange);
         this._label = this.plainField();
         where.addChild(this._label);
         where.addChild(this._dropdown);
         this._shown = "";
         this.fill();
      }

      // The e-mail box the selector stands on, and the line that opens below
      // it: `login` under its `loginTF` label, the box the player types an
      // address into. From the client's own `gui_lobby` library.
      private function takeTheirRow(form:Sprite) : void
      {
         var typed:Object = field(form, "login");
         if(typed is DisplayObject)
         {
            this._theirRow = DisplayObject(typed);
            this._theirLabel = field(form, "loginTF") as DisplayObject;
         }
      }

      // The native fields below the e-mail line, which move down with it when
      // it opens. The password box first (`_below[0]`), so the line step can
      // be read from it, then the rest. Whatever this form lacks is left out.
      // The register and recovery links are not here on purpose: see `_below`.
      private function takeBelow(form:Sprite) : void
      {
         this._below = [];
         var keys:Array = ["pass", "passwordTF", "rememberPwdCheckbox", "submit"];
         for each(var key:String in keys)
         {
            var c:Object = field(form, key);
            if(c is DisplayObject)
            {
               this._below.push(c);
            }
         }
      }

      // Everything this added, taken back out, and the native fields put back
      // where the client had them -- the form outlives this row (the view
      // stack keeps it and shows it again), so a field left shifted or hidden
      // would be a broken form the next time it is shown.
      private function give() : void
      {
         this.restoreNative();
         if(this._theirRow != null)
         {
            this._theirRow.visible = true;
            this._theirRow = null;
         }
         if(this._theirLabel != null)
         {
            this._theirLabel.visible = true;
            this._theirLabel = null;
         }
         this._below = [];
         this._nativeDy = new Dictionary(true);
         this._other = false;
         this._native = false;
         this._shifted = false;
         this._menuWidth = 0;
         if(this._dropdown != null)
         {
            this._dropdown.removeEventListener(ListEvent.INDEX_CHANGE, this.onIndexChange);
            if(this._dropdown.parent != null)
            {
               this._dropdown.parent.removeChild(this._dropdown);
            }
            this._dropdown.dispose();
            this._dropdown = null;
         }
         if(this._label != null)
         {
            if(this._label.parent != null)
            {
               this._label.parent.removeChild(this._label);
            }
            this._label = null;
         }
         this._form = null;
         this._anchor = null;
         this._ids = [];
         this._shown = "";
      }

      // Put the native fields back at their measured home, so a form only
      // hidden (not removed) is whole again when it returns.
      private function restoreNative() : void
      {
         if(this._anchor == null)
         {
            return;
         }
         this.homeOf(this._theirRow);
         this.homeOf(this._theirLabel);
         for each(var c:DisplayObject in this._below)
         {
            this.homeOf(c);
         }
      }

      private function homeOf(target:DisplayObject) : void
      {
         if(target != null && this._nativeDy[target] != undefined)
         {
            target.y = Math.round(this._anchor.y + Number(this._nativeDy[target]));
         }
      }

      // The label beside the row, in the form's own type. Copied from the
      // server's label when there is one.
      private function plainField() : TextField
      {
         var made:TextField = new TextField();
         made.selectable = false;
         made.mouseEnabled = false;
         made.multiline = false;
         made.autoSize = TextFieldAutoSize.RIGHT;
         var sample:Object = field(this._form, "serverTF");
         if(!(sample is TextField))
         {
            sample = field(this._form, "serverField");
         }
         var source:TextField = sample as TextField;
         if(source != null)
         {
            made.defaultTextFormat = source.getTextFormat();
            made.embedFonts = source.embedFonts;
            made.antiAliasType = source.antiAliasType;
            made.gridFitType = source.gridFitType;
            made.filters = source.filters;
         }
         else
         {
            var fallback:TextFormat = new TextFormat();
            fallback.align = TextFormatAlign.RIGHT;
            made.defaultTextFormat = fallback;
         }
         return made;
      }

      private function onFrame(event:Event) : void
      {
         if(this._form == null)
         {
            return;
         }
         if(hidden(this._form) || hidden(this._anchor))
         {
            delete this._searched[this._form];
            this.give();
            this._note = "the login form went away";
            return;
         }
         this.fill();
         this.layout();
         this.place();
      }

      private function fill() : void
      {
         if(this._dropdown == null)
         {
            return;
         }
         var wanted:String = this.accountsEnabled ? (this.accountLines || "") : "";
         if(wanted != this._shown)
         {
            this._shown = wanted;
            this._ids = [];
            var labels:Array = [];
            for each(var line:String in wanted.split("\n"))
            {
               var cut:int = line.indexOf("\t");
               if(cut > 0)
               {
                  this._ids.push(line.substring(0, cut));
                  labels.push(line.substring(cut + 1));
               }
            }
            this._menuWidth = this.widest(labels);
            this._quiet = true;
            this._dropdown.menuRowCount = labels.length;
            this._dropdown.dataProvider = new DataProvider(labels);
            this._quiet = false;
         }
         var hasRows:Boolean = this.accountsEnabled && this._ids.length > 0;
         // The selector is ALWAYS on screen when there are rows -- it is its
         // own line now, not a stand-in for the e-mail box. The e-mail line
         // opens only when "Other account..." is the chosen row, matched by
         // value (accountOther) so the row may sit anywhere in the list.
         this._other = hasRows && this.accountChosen != "" && this.accountChosen == this.accountOther;
         // No rows means no selector, and then hiding the e-mail line leaves a
         // form with no way into it at all: no account to pick, nowhere to
         // type one. Measured in the client on 2026-12-08 with `remember` off,
         // which is the DEFAULT, so this was every player who signed out --
         // the only way back in was the Game Center button.
         this._native = !hasRows;
         this._dropdown.visible = hasRows;
         this._label.visible = hasRows;
         if(this._label.text != this._labelText)
         {
            this._label.text = this._labelText;
         }
         // The chosen row, or none at all: an empty accountChosen (and one
         // that matches no row) leaves the selector showing nothing, which is
         // the "pick an account" state.
         var at:int = this._ids.indexOf(this.accountChosen);
         if(this._dropdown.selectedIndex != at)
         {
            this._quiet = true;
            this._dropdown.selectedIndex = at;
            this._quiet = false;
         }
      }

      // Measure the native positions while nothing is shifted, then move the
      // e-mail line and everything below it down one line when it is open, or
      // put them home when it is not. Done every frame because the form writes
      // its own fields again on every redraw.
      private function layout() : void
      {
         if(this._anchor == null)
         {
            return;
         }
         // Only while collapsed AND not shifted last frame, so a measurement
         // never reads a field this still has moved. `!_other` alone is not
         // enough: the frame that collapses the line has `_other` false while
         // the fields are still at last frame's shifted position (the move
         // back happens below), and measuring there would bake the shift into
         // the baseline. `_shifted` is that one-frame lag.
         if(!this._other && !this._shifted)
         {
            this.measure(this._theirRow);
            this.measure(this._theirLabel);
            for each(var m:DisplayObject in this._below)
            {
               this.measure(m);
            }
         }
         var step:Number = this.lineStep();
         var shift:Number = this._other ? step : 0;
         // The e-mail box and its label: shown and dropped a line when open,
         // hidden and left where they are when collapsed (the selector covers
         // that line).
         // Shown when we opened it, and shown when there is no selector to
         // replace it with. Hidden only in the one case it is covered: a
         // selector is up and another row than "Other account..." is chosen.
         var theirs:Boolean = this._other || this._native;
         if(this._theirRow != null)
         {
            this._theirRow.visible = theirs;
            this.moveTo(this._theirRow, shift);
         }
         if(this._theirLabel != null)
         {
            this._theirLabel.visible = theirs;
            this.moveTo(this._theirLabel, shift);
         }
         for each(var c:DisplayObject in this._below)
         {
            this.moveTo(c, shift);
         }
         // Read next frame's measure guard: the fields are shifted iff this
         // frame moved them, so the frame after a collapse (shift 0 here, back
         // to native) is the first that may measure again.
         this._shifted = shift != 0;
      }

      private function measure(target:DisplayObject) : void
      {
         if(target != null)
         {
            this._nativeDy[target] = target.y - this._anchor.y;
         }
      }

      private function moveTo(target:DisplayObject, shift:Number) : void
      {
         if(target != null && this._nativeDy[target] != undefined)
         {
            target.y = Math.round(this._anchor.y + Number(this._nativeDy[target]) + shift);
         }
      }

      // One native line, read from the form's own spacing: the gap between
      // the e-mail box and the password box below it. A fallback of the
      // e-mail box's own height keeps the shift sane if either is missing.
      private function lineStep() : Number
      {
         if(this._theirRow != null && this._below.length > 0)
         {
            var pass:DisplayObject = DisplayObject(this._below[0]);
            if(this._nativeDy[this._theirRow] != undefined && this._nativeDy[pass] != undefined)
            {
               var gap:Number = Number(this._nativeDy[pass]) - Number(this._nativeDy[this._theirRow]);
               if(gap > 0)
               {
                  return gap;
               }
            }
         }
         if(this._theirRow != null && this._theirRow.height > 0)
         {
            return this._theirRow.height + DEFAULT_GAP;
         }
         return this._dropdown != null ? this._dropdown.height + DEFAULT_GAP : 0;
      }

      private function widest(labels:Array) : Number
      {
         if(this._label == null)
         {
            return 0;
         }
         var held:String = this._label.text;
         var found:Number = 0;
         for each(var text:String in labels)
         {
            this._label.text = text;
            found = Math.max(found, this._label.width);
         }
         this._label.text = held;
         return found + MENU_MARGIN;
      }

      // The selector on its own line, centred on the e-mail box's NATIVE line
      // (the line it stands on) so it stays put while that box drops away in
      // "Other account..." mode. Both are children of the same container, and
      // the form moves, so this is done every frame.
      private function place() : void
      {
         if(this._dropdown == null || !this._dropdown.visible || this._anchor == null)
         {
            return;
         }
         var parts:Array = (this.accountPlacement || "").split(",");
         var dx:Number = parts.length > 0 ? Number(parts[0]) : 0;
         var dy:Number = parts.length > 1 ? Number(parts[1]) : 0;
         var width:Number = parts.length > 2 ? Number(parts[2]) : 0;
         if(isNaN(dx))
         {
            dx = 0;
         }
         if(isNaN(dy))
         {
            dy = 0;
         }
         if(isNaN(width) || width <= 0)
         {
            // As wide as the e-mail box it stands on, never narrower than the
            // server dropdown above it: the box is the wider of the two.
            width = this._theirRow != null
               ? Math.max(this._anchor.width, this._theirRow.width)
               : this._anchor.width;
         }
         if(this._dropdown.width != width)
         {
            this._dropdown.width = width;
         }
         var menu:Number = Math.max(width, this._menuWidth);
         if(this._dropdown.menuWidth != menu)
         {
            this._dropdown.menuWidth = menu;
         }
         // The e-mail box's native offset from the server, centred: the line
         // it would sit on if this row were not here. Cached, so it holds
         // while the box is shifted away in "Other account..." mode.
         var base:Number = this._theirRow != null && this._nativeDy[this._theirRow] != undefined
            ? Number(this._nativeDy[this._theirRow]) + (this._theirRow.height - this._dropdown.height) / 2
            : this._anchor.height + DEFAULT_GAP;
         this._dropdown.x = Math.round(this._anchor.x + dx);
         this._dropdown.y = Math.round(this._anchor.y + base + dy);
         this._label.x = Math.round(this._dropdown.x - LABEL_GAP - this._label.width);
         this._label.y = Math.round(this._dropdown.y + (this._dropdown.height - this._label.height) / 2);
      }

      // Kept rather than written straight to the field: Python pushes this
      // whenever it likes, and the field only exists once a form has been
      // found. `fill` puts it on.
      public function set accountLabel(value:String) : void
      {
         this._labelText = value || "";
      }

      private function onIndexChange(event:ListEvent) : void
      {
         if(this._quiet)
         {
            return;
         }
         var at:int = this._dropdown.selectedIndex;
         if(at >= 0 && at < this._ids.length)
         {
            this._picked = this._ids[at];
         }
      }
   }
}
