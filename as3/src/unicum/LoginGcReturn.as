package unicum
{
   import flash.display.DisplayObject;
   import flash.display.DisplayObjectContainer;
   import flash.display.Sprite;
   import flash.events.Event;
   import flash.utils.Dictionary;
   import flash.utils.getQualifiedClassName;
   import scaleform.clik.events.ButtonEvent;

   // The "use the Game Center account" button on the login screen's e-mail
   // form. It is the way back the client has no button for: "Switch Account"
   // goes Game Center -> e-mail, and nothing goes the other way. This adds it.
   //
   // It only DISPLAYS the Game Center card (Python calls as_showFilledLoginFormS
   // and arms the one-click on CONNECT); it never signs in itself. Lives in the
   // lobby view like LoginAccounts and LoginGameCenter, a plain helper, not a
   // second wulf view.
   //
   // HOW THE FORM IS FOUND: by what it has -- a Sprite with `pass` (the
   // password input, which only the e-mail form has) and `submit`, and NOT
   // `changeAccount` (which only the Game Center form has). The button sits
   // under `submit`, the client's own CONNECT.
   public class LoginGcReturn
   {
      private static const MAX_DEPTH:int = 16;

      private static const DEFAULT_GAP:int = 6;

      //: The button's label, from Python.
      public var gcReturnLabel:String = "";

      //: Whether Python wants the button shown at all.
      public var gcReturnEnabled:Boolean = true;

      //: The button's tooltip, "{HEADER}..{/HEADER}{BODY}..{/BODY}" (TooltipTags).
      public var gcReturnTooltip:String = "";

      //: "dx,dy,width" from Python, each optional: dx/dy move the button from
      //: under CONNECT, width 0 copies its width. Here so a placement fix
      //: costs a save, not a client restart (core/views.py).
      public var gcReturnPlacement:String = "";

      private var _host:Sprite;

      private var _form:Sprite = null;

      private var _anchor:DisplayObject = null;

      private var _button:Object = null;

      private var _shownLabel:String = "";

      private var _shownTooltip:String = "";

      private var _clicked:Boolean = false;

      private var _searched:Dictionary = new Dictionary(true);

      private var _note:String = "no e-mail form seen yet";

      public function LoginGcReturn(host:Sprite)
      {
         this._host = host;
         App.stage.addEventListener(Event.ADDED, this.onAdded, true, 0, true);
         host.addEventListener(Event.ENTER_FRAME, this.onFrame);
         this.search(App.stage, 0);
      }

      public function look() : void
      {
         if(this._form != null)
         {
            return;
         }
         this._searched = new Dictionary(true);
         this.search(App.stage, 0);
      }

      // Whether the player clicked the button since Python last asked. A call,
      // not a property: the proxy Python holds this view by reads a property
      // once and answers from that copy ever after.
      public function takeClick() : String
      {
         var clicked:Boolean = this._clicked;
         this._clicked = false;
         return clicked ? "1" : "";
      }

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
         return "form " + name(this._form) + ", submit at "
            + int(this._anchor.x) + "," + int(this._anchor.y)
            + " size " + int(this._anchor.width) + "x" + int(this._anchor.height)
            + ", button at "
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

      // The e-mail form: a Sprite with a password input and a submit, and no
      // Switch Account button (that one belongs to the Game Center form).
      private static function accepts(target:Object) : Boolean
      {
         return target is Sprite
            && !hidden(DisplayObject(target))
            && field(target, "pass") is DisplayObject
            && field(target, "submit") is DisplayObject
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
         this._anchor = DisplayObject(field(form, "submit"));
         var where:DisplayObjectContainer = this._anchor.parent;
         if(where == null)
         {
            this._note = "the submit button is in nothing";
            return;
         }
         this._form = form;
         this._button = App.utils.classFactory.getComponent("ButtonNormal", DisplayObject);
         this._button.label = this.gcReturnLabel;
         this._shownLabel = this.gcReturnLabel;
         this._button.tooltip = this.gcReturnTooltip;
         this._shownTooltip = this.gcReturnTooltip;
         this._button.addEventListener(ButtonEvent.CLICK, this.onClick);
         where.addChild(DisplayObject(this._button));
         this._button.validateNow();
         this.place();
      }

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
            this._note = "the e-mail form went away";
            return;
         }
         this._button.visible = this.gcReturnEnabled;
         if(this._shownLabel != this.gcReturnLabel)
         {
            this._shownLabel = this.gcReturnLabel;
            this._button.label = this.gcReturnLabel;
         }
         if(this._shownTooltip != this.gcReturnTooltip)
         {
            this._shownTooltip = this.gcReturnTooltip;
            this._button.tooltip = this.gcReturnTooltip;
         }
         this.place();
      }

      // Under CONNECT, in its own coordinates: both are children of the same
      // container, and the form moves, so this is done every frame.
      private function place() : void
      {
         if(this._button == null || !this._button.visible)
         {
            return;
         }
         var parts:Array = (this.gcReturnPlacement || "").split(",");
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
            width = this._anchor.width;
         }
         if(this._button.width != width)
         {
            this._button.width = width;
         }
         // dx/dy NUDGE the button from its default spot -- directly under the
         // anchor (CONNECT), one gap below it. A nudge, not an absolute offset,
         // so a placement can pull the button in tight even when the anchor's
         // box is padded by a glow, which is CONNECT's case: its reported
         // height runs well past the button a player sees.
         this._button.x = Math.round(this._anchor.x + dx);
         this._button.y = Math.round(this._anchor.y + this._anchor.height + DEFAULT_GAP + dy);
      }

      private function onClick(event:ButtonEvent) : void
      {
         this._clicked = true;
      }
   }
}
