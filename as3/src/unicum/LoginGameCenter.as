package unicum
{
   import flash.display.DisplayObject;
   import flash.display.DisplayObjectContainer;
   import flash.display.Sprite;
   import flash.events.Event;
   import flash.utils.Dictionary;
   import flash.utils.getQualifiedClassName;
   import scaleform.clik.events.ButtonEvent;

   // The "Open Game Center" button on the login screen's Game Center form.
   //
   // The client already shows the Game Center account with its own CONNECT and
   // a native "Switch Account" that goes Game Center -> e-mail. What it has no
   // way to do is CHANGE which Game Center account is active, because the WGC
   // module cannot list or choose one (accounts/__init__.py). So this adds a
   // native button that opens the Game Center app, where the choice is made;
   // Python runs the open (accounts/game_center.py), this only reports the
   // click.
   //
   // Lives in the lobby view like LoginAccounts, and for the same reason: the
   // login screen is the `scaleform/lobby` app, so this view is already loaded
   // when the form appears. It is a plain helper, not a second wulf view, which
   // would destroy the first.
   //
   // HOW THE FORM IS FOUND: by what it has, not what it is called -- a Sprite
   // carrying `changeAccount` (the Switch Account button, which only the Game
   // Center form has) and `submit`. Naming `FilledLoginForm` here would make a
   // renamed class a silent failure; `changeAccount` is also the thing this
   // sits under, so the test and the purpose are one fact.
   public class LoginGameCenter
   {
      private static const MAX_DEPTH:int = 16;

      private static const DEFAULT_GAP:int = 6;

      //: The button's label, from Python, so the client's own word for the
      //: Game Center is used rather than one hardcoded here.
      public var gameCenterLabel:String = "";

      //: Whether Python wants the button shown at all.
      public var gameCenterEnabled:Boolean = true;

      //: The Game Center account's name, from Python, kept current with the
      //: Game Center app. Written onto the form's own account field, because
      //: the client does not refresh that field when the player switches
      //: account in the app while the login form is up. Empty leaves the
      //: client's own name alone.
      public var gameCenterAccount:String = "";

      //: The button's tooltip, from Python, in the client's own
      //: "{HEADER}..{/HEADER}{BODY}..{/BODY}" format (TooltipTags). Not everyone
      //: knows the Game Center account can be changed from here, so the button
      //: says what it does. Empty leaves no tooltip.
      public var gameCenterTooltip:String = "";

      //: "dx,dy,width" from Python, each optional: dx/dy move the button from
      //: under the Switch Account button, width 0 copies its width. Here so a
      //: placement fix costs a save, not a client restart (core/views.py).
      public var gameCenterPlacement:String = "";

      private var _host:Sprite;

      private var _form:Sprite = null;

      private var _anchor:DisplayObject = null;

      private var _button:Object = null;

      //: The form's own field naming the account, written with the current
      //: Game Center account so a switch in the app shows here.
      private var _name:Object = null;

      private var _shownLabel:String = "";

      private var _shownTooltip:String = "";

      private var _opened:Boolean = false;

      private var _searched:Dictionary = new Dictionary(true);

      private var _note:String = "no Game Center form seen yet";

      public function LoginGameCenter(host:Sprite)
      {
         this._host = host;
         App.stage.addEventListener(Event.ADDED, this.onAdded, true, 0, true);
         host.addEventListener(Event.ENTER_FRAME, this.onFrame);
         this.search(App.stage, 0);
      }

      // Look for the form again, forgetting what was walked before. Python
      // calls this while the login screen is up and nothing has been found:
      // the form is added to the stage before its own components are built,
      // so the one sweep the ADDED event triggers can walk past a form whose
      // `changeAccount` is still null. See LoginAccounts.look.
      public function look() : void
      {
         if(this._form != null)
         {
            return;
         }
         this._searched = new Dictionary(true);
         this.search(App.stage, 0);
      }

      // Whether the player clicked the button since Python last asked. A call
      // and not a property: the proxy Python holds this view by reads a
      // property once and answers from that copy ever after.
      public function takeOpen() : String
      {
         var opened:Boolean = this._opened;
         this._opened = false;
         return opened ? "1" : "";
      }

      // What this found, for Python to log.
      public function report() : String
      {
         if(this._form == null)
         {
            return this._note;
         }
         if(this._button == null)
         {
            return "form " + name(this._form) + ", no button";
         }
         return "form " + name(this._form) + ", button at "
            + int(this._button.x) + "," + int(this._button.y)
            + " size " + int(this._button.width) + "x" + int(this._button.height)
            + (this._button.visible ? " shown" : " hidden");
      }

      public function dispose() : void
      {
         App.stage.removeEventListener(Event.ADDED, this.onAdded, true);
         this._host.removeEventListener(Event.ENTER_FRAME, this.onFrame);
         this.give();
         this._searched = new Dictionary(true);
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

      // Off screen: gone from the stage, or under something switched off. The
      // view stack HIDES the form it is leaving rather than removing it, so
      // `stage == null` alone would keep the button on the Game Center form
      // while the e-mail form is in front. See LoginAccounts.hidden.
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

      // The Game Center form: a Sprite with a Switch Account button and a
      // submit on it. `changeAccount` is the Game Center form's own, so the
      // e-mail form (no changeAccount) is not mistaken for it.
      private static function accepts(target:Object) : Boolean
      {
         return target is Sprite
            && !hidden(DisplayObject(target))
            && field(target, "changeAccount") is DisplayObject
            && field(target, "submit") is DisplayObject;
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
         this._anchor = DisplayObject(field(form, "changeAccount"));
         var where:DisplayObjectContainer = this._anchor.parent;
         if(where == null)
         {
            this._note = "the Switch Account button is in nothing";
            return;
         }
         this._form = form;
         this._name = field(form, "accountNameField");
         this._button = App.utils.classFactory.getComponent("ButtonNormal", DisplayObject);
         this._button.label = this.gameCenterLabel;
         this._shownLabel = this.gameCenterLabel;
         this._button.tooltip = this.gameCenterTooltip;
         this._shownTooltip = this.gameCenterTooltip;
         this._button.addEventListener(ButtonEvent.CLICK, this.onClick);
         where.addChild(DisplayObject(this._button));
         this._button.validateNow();
         this.place();
      }

      // Everything this added, taken back out. A view is reloaded when its SWF
      // changes, and a button left behind would be a second one next time.
      private function give() : void
      {
         if(this._button != null)
         {
            this._button.removeEventListener(ButtonEvent.CLICK, this.onClick);
            if(this._button.parent != null)
            {
               DisplayObjectContainer(this._button.parent).removeChild(DisplayObject(this._button));
            }
            try
            {
               this._button.dispose();
            }
            catch(error:Error)
            {
            }
            this._button = null;
         }
         this._name = null;
         this._form = null;
         this._anchor = null;
         this._shownLabel = "";
         this._shownTooltip = "";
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
            this._note = "the Game Center form went away";
            return;
         }
         this._button.visible = this.gameCenterEnabled;
         if(this._shownLabel != this.gameCenterLabel)
         {
            this._shownLabel = this.gameCenterLabel;
            this._button.label = this.gameCenterLabel;
         }
         if(this._shownTooltip != this.gameCenterTooltip)
         {
            this._shownTooltip = this.gameCenterTooltip;
            this._button.tooltip = this.gameCenterTooltip;
         }
         this.showAccount();
         this.place();
      }

      // Under the Switch Account button, in its own coordinates: both are
      // children of the same container, and the form moves, so this is done
      // every frame rather than once.
      private function place() : void
      {
         if(this._button == null || !this._button.visible)
         {
            return;
         }
         var parts:Array = (this.gameCenterPlacement || "").split(",");
         var dx:Number = parts.length > 0 ? Number(parts[0]) : 0;
         var dy:Number = parts.length > 1 ? Number(parts[1]) : 0;
         var width:Number = parts.length > 2 ? Number(parts[2]) : 0;
         if(isNaN(dx))
         {
            dx = 0;
         }
         if(isNaN(dy) || dy == 0)
         {
            dy = this._anchor.height + DEFAULT_GAP;
         }
         if(isNaN(width) || width <= 0)
         {
            width = this._anchor.width;
         }
         if(this._button.width != width)
         {
            this._button.width = width;
         }
         this._button.x = Math.round(this._anchor.x + dx);
         this._button.y = Math.round(this._anchor.y + dy);
      }

      // Write the current Game Center account onto the form's own name field,
      // set every frame when it differs rather than once, because the client
      // rewrites that field from its VO whenever it redraws the form. Empty
      // from Python leaves the client's own name alone.
      private function showAccount() : void
      {
         if(this._name == null || this.gameCenterAccount == "")
         {
            return;
         }
         try
         {
            if(this._name.label != this.gameCenterAccount)
            {
               this._name.label = this.gameCenterAccount;
            }
         }
         catch(error:Error)
         {
         }
      }

      private function onClick(event:ButtonEvent) : void
      {
         this._opened = true;
      }
   }
}
