import io
import datetime
import random
import discord
import asyncio
from PIL import Image, ImageDraw
from discord import app_commands, ui
from discord.ext import commands
from config import COLOR_PRIMARY, COLOR_SUCCESS, COLOR_ERROR, COLOR_WARNING

class ShopSelect(ui.Select):
    def __init__(self, db, items, currency, member_id):
        self.db = db
        self.currency = currency
        self.items = items # Format [(item, price)]
        self.member_id = member_id
        
        options = []
        for item, price in items:
            options.append(discord.SelectOption(
                label=item,
                description=f"Price: {price} {currency}",
                value=item
            ))
            
        super().__init__(placeholder="Select an item to purchase...", min_values=1, max_values=1, options=options)

    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.member_id:
            return await interaction.response.send_message("This menu is not for you.", ephemeral=True)
            
        selected_item = self.values[0]
        price = next((p for i, p in self.items if i == selected_item), None)
        
        if price is None:
            return await interaction.response.send_message("Item no longer available.", ephemeral=True)
            
        balance, _, _, _ = self.db.get_user_data(interaction.user.id)
        
        if balance < price:
            return await interaction.response.send_message(f"You don't have enough {self.currency} to buy this!", ephemeral=True)
            
        self.db.update_balance(interaction.user.id, -price)
        self.db.add_item(interaction.user.id, selected_item)
        
        await interaction.response.send_message(f"Successfully purchased **{selected_item}** for **{price} {self.currency}**!", ephemeral=False)

class ShopView(ui.View):
    def __init__(self, db, items, currency, member_id):
        super().__init__(timeout=60)
        self.add_item(ShopSelect(db, items, currency, member_id))

class GiveItemSelect(ui.Select):
    def __init__(self, db, items, target_member):
        self.db = db
        self.target_member = target_member
        
        options = [discord.SelectOption(label=item, value=item) for item, _ in items]
        super().__init__(placeholder="Select an item to give...", min_values=1, max_values=1, options=options)

    async def callback(self, interaction: discord.Interaction):
        selected_item = self.values[0]
        self.db.add_item(self.target_member.id, selected_item)
        await interaction.response.send_message(f"Successfully gave **{selected_item}** to **{self.target_member.display_name}**.", ephemeral=False)

class GiveItemView(ui.View):
    def __init__(self, db, items, target_member, page=0):
        super().__init__(timeout=60)
        self.db = db
        self.items = items
        self.target_member = target_member
        self.page = page
        self.items_per_page = 20
        
        start = self.page * self.items_per_page
        end = start + self.items_per_page
        current_items = self.items[start:end]
        
        self.add_item(GiveItemSelect(db, current_items, target_member))
        
        if self.page > 0:
            prev_btn = ui.Button(label="Previous", style=discord.ButtonStyle.secondary)
            prev_btn.callback = self.prev_page
            self.add_item(prev_btn)
            
        if end < len(self.items):
            next_btn = ui.Button(label="Next", style=discord.ButtonStyle.secondary)
            next_btn.callback = self.next_page
            self.add_item(next_btn)

    async def prev_page(self, interaction: discord.Interaction):
        self.page -= 1
        await self.update_view(interaction)

    async def next_page(self, interaction: discord.Interaction):
        self.page += 1
        await self.update_view(interaction)

    async def update_view(self, interaction: discord.Interaction):
        # Clear existing items
        self.clear_items()
        
        start = self.page * self.items_per_page
        end = start + self.items_per_page
        current_items = self.items[start:end]
        
        self.add_item(GiveItemSelect(self.db, current_items, self.target_member))
        
        if self.page > 0:
            prev_btn = ui.Button(label="Previous", style=discord.ButtonStyle.secondary)
            prev_btn.callback = self.prev_page
            self.add_item(prev_btn)
            
        if end < len(self.items):
            next_btn = ui.Button(label="Next", style=discord.ButtonStyle.secondary)
            next_btn.callback = self.next_page
            self.add_item(next_btn)
            
        await interaction.response.edit_message(view=self)

class BlackjackView(ui.View):
    def __init__(self, bot, user_id, bet):
        super().__init__(timeout=120)
        self.bot = bot
        self.user_id = user_id
        self.bet = bet
        self.deck = [
            "ace", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "jack", "queen", "king"
        ] * 4
        random.shuffle(self.deck)
        self.player_hand = [self.deck.pop(), self.deck.pop()]
        self.dealer_hand = [self.deck.pop(), self.deck.pop()]
        self.game_over = False

    def get_hand_value(self, hand):
        value = 0
        aces = 0
        vals = {
            "ace": 11, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "jack": 10, "queen": 10, "king": 10
        }
        for card in hand:
            value += vals.get(card, 0)
            if card == "ace": aces += 1
        while value > 21 and aces:
            value -= 10
            aces -= 1
        return value

    def create_blackjack_image(self, reveal_dealer=False):
        print(f"[DEBUG] Generating Blackjack image. reveal_dealer={reveal_dealer}")
        card_dir = "./graphics/cards/"
        try:
            # Load provided background
            image = Image.open(f"{card_dir}background.png").convert("RGB")
            # Resize background to a standard size for better control
            image = image.resize((800, 500), Image.Resampling.BICUBIC)
        except Exception as e:
            print(f"[ERROR] Failed to load background: {e}")
            image = Image.new("RGB", (800, 500), (34, 139, 34))
            
        draw = ImageDraw.Draw(image)
        # Standardize target height for all cards to keep size consistent
        target_h = 160
        target_w = 110 # Max width
        
        # Maximize spacing dynamically based on hand size
        max_cards = max(len(self.player_hand), len(self.dealer_hand))
        available_w = 800 - 180
        if max_cards > 1:
            spacing = min(35, (available_w - (max_cards * target_w)) // (max_cards - 1))
            spacing = max(-40, spacing)
        else:
            spacing = 35
            
        start_x = 120 # Better room for cards

        # Helper to process cards and add a subtle white card shape back to narrow ones if needed
        def get_card_img(card_name):
            try:
                raw_img = Image.open(f"{card_dir}{card_name}.png").convert("RGBA")
                bbox = raw_img.getbbox()
                if not bbox: return None
                cropped = raw_img.crop(bbox)
                
                # Rescale based on height first to keep all cards visually tall
                cw, ch = cropped.size
                scale = target_h / ch
                new_w, new_h = int(cw * scale), target_h
                rescaled = cropped.resize((new_w, new_h), Image.Resampling.BICUBIC)
                
                # If narrow (like an Ace), center on a 110-width canvas
                canvas_w = max(target_w, new_w)
                canvas = Image.new("RGBA", (canvas_w, target_h), (0,0,0,0))
                px = (canvas_w - new_w) // 2
                canvas.paste(rescaled, (px, 0))
                return canvas
            except Exception as e:
                return None

        # Try to load a different font for the badge
        try:
            from PIL import ImageFont
            font = ImageFont.truetype("cour.ttf", 22) # Courier font, smaller size
        except:
            try:
                font = ImageFont.truetype("arial.ttf", 22)
            except:
                font = None

        def draw_shadowed_card(pos, card_img=None, hidden=False):
            shadow_offset = 6
            if hidden:
                # Shadow for hidden card
                draw.rectangle([pos[0]+shadow_offset, pos[1]+shadow_offset, pos[0]+target_w+shadow_offset, pos[1]+target_h+shadow_offset], fill=(0, 0, 0, 100))
                # Face for hidden card
                draw.rectangle([pos[0], pos[1], pos[0]+target_w, pos[1]+target_h], fill=(20, 20, 35), outline=(218, 165, 32), width=3)
                draw.line([pos[0]+5, pos[1]+5, pos[0]+target_w-5, pos[1]+target_h-5], fill=(218, 165, 32), width=1)
                draw.line([pos[0]+target_w-5, pos[1]+5, pos[0]+5, pos[1]+target_h-5], fill=(218, 165, 32), width=1)
            elif card_img:
                # SHAPED Shadow: Paste a black version using card's own mask
                shadow_mask = card_img.split()[-1] # Alpha channel
                shadow_temp = Image.new("RGBA", card_img.size, (0, 0, 0, 120))
                image.paste(shadow_temp, (pos[0]+shadow_offset, pos[1]+shadow_offset), shadow_mask)
                # Paste actual card
                image.paste(card_img, pos, card_img)

        # Dealer row (Shifted)
        for i, card in enumerate(self.dealer_hand):
            pos = (start_x + (target_w + spacing) * i, 120)
            if i == 1 and not reveal_dealer and not self.game_over:
                draw_shadowed_card(pos, hidden=True)
            else:
                draw_shadowed_card(pos, card_img=get_card_img(card))

        # Player row (Shifted)
        for i, card in enumerate(self.player_hand):
            pos = (start_x + (target_w + spacing) * i, 310)
            draw_shadowed_card(pos, card_img=get_card_img(card))

        # Compact Bet Badge
        badge_text = f"BET: {self.bet}"
        badge_box = [620, 20, 785, 60]
        draw.rectangle(badge_box, fill=(218, 165, 32), outline=(0,0,0), width=2)
        if font:
            draw.text((702, 40), badge_text, font=font, fill=(0,0,0), anchor="mm")
        else:
            # Fallback text
            draw.text((702, 40), badge_text, fill=(0,0,0), anchor="mm")
        
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        buffer.seek(0)
        return discord.File(buffer, filename="blackjack.png")

    def format_hand(self, hand):
        # Format ['king', 'ace'] to 'King, Ace'
        return ", ".join(card.capitalize() for card in hand)

    async def end_game(self, interaction, result_text, win_amount):
        self.game_over = True
        self.clear_items()
        
        # Update balance
        if win_amount > 0:
            self.bot.db.update_balance(self.user_id, win_amount)
            
        balance, _, _, _ = self.bot.db.get_user_data(self.user_id)
        currency = self.bot.db.get_setting("currency_name", "Coins")
        
        embed = discord.Embed(title="Game Over", color=COLOR_PRIMARY if win_amount == 0 else (COLOR_SUCCESS if win_amount > 0 else COLOR_ERROR))
        embed.add_field(name="Dealer's Hand", value=f"{self.format_hand(self.dealer_hand)}\n(Total: {self.get_hand_value(self.dealer_hand)})", inline=True)
        embed.add_field(name="Your Hand", value=f"{self.format_hand(self.player_hand)}\n(Total: {self.get_hand_value(self.player_hand)})", inline=True)
        embed.add_field(name="Result", value=result_text, inline=True)
        embed.add_field(name="New Balance", value=f"{balance} {currency}", inline=False)
        if win_amount > self.bet:
            embed.add_field(name="Winnings", value=f"**{win_amount - self.bet} {currency}**", inline=False)
        elif win_amount == self.bet: # Tied
            embed.add_field(name="Winnings", value="**0 (Pushed)**", inline=False)
            
        file = self.create_blackjack_image(reveal_dealer=True)
        if interaction.response.is_done():
            await interaction.edit_original_response(embed=embed, view=self, attachments=[file])
        else:
            await interaction.response.edit_message(embed=embed, view=self, attachments=[file])

    def create_game_embed(self):
        currency = self.bot.db.get_setting("currency_name", "Coins")
        embed = discord.Embed(title="Blackjack", color=COLOR_PRIMARY)
        # Only show value for the first dealer card during play
        visible_dealer_hand = [self.dealer_hand[0]]
        dealer_val = self.get_hand_value(visible_dealer_hand)
        player_val = self.get_hand_value(self.player_hand)
        
        embed.add_field(name="Dealer's Hand", value=f"{self.format_hand(visible_dealer_hand)}, ???\n(Visible: {dealer_val})", inline=True)
        embed.add_field(name="Your Hand", value=f"{self.format_hand(self.player_hand)}\n(Total: {player_val})", inline=True)
        embed.add_field(name="Bet", value=f"{self.bet} {currency}", inline=True)
        return embed

    @ui.button(label="Hit", style=discord.ButtonStyle.success)
    async def hit(self, interaction: discord.Interaction, button: ui.Button):
        if interaction.user.id != self.user_id: 
            return await interaction.response.send_message("This game is not for you.", ephemeral=True)
        await interaction.response.defer()
        self.player_hand.append(self.deck.pop())
        if self.get_hand_value(self.player_hand) > 21:
            await self.end_game(interaction, "Burst! You lost.", 0)
        else:
            file = self.create_blackjack_image()
            await interaction.edit_original_response(embed=self.create_game_embed(), attachments=[file])

    @ui.button(label="Stand", style=discord.ButtonStyle.danger)
    async def stand(self, interaction: discord.Interaction, button: ui.Button):
        if interaction.user.id != self.user_id:
            return await interaction.response.send_message("This game is not for you.", ephemeral=True)
        await interaction.response.defer()
        # Dealer plays
        while self.get_hand_value(self.dealer_hand) < 17:
            self.dealer_hand.append(self.deck.pop())
            
        p_val = self.get_hand_value(self.player_hand)
        d_val = self.get_hand_value(self.dealer_hand)
        
        if d_val > 21:
            await self.end_game(interaction, "Dealer burst! You win!", self.bet * 2)
        elif d_val > p_val:
            await self.end_game(interaction, "Dealer wins.", 0)
        elif d_val < p_val:
            await self.end_game(interaction, "You win!", self.bet * 2)
        else:
            await self.end_game(interaction, "It's a tie!", self.bet) # Push

class HiddenFortuneView(ui.View):
    def __init__(self, bot, user_id, cog):
        super().__init__(timeout=300)
        self.bot = bot
        self.user_id = user_id
        self.db = bot.db
        self.cog = cog
        self.bet = 100
        self.spins = 0
        self.total_bet = 0
        self.total_won = 0
        self.status = f"Bet set to {self.bet}. Ready to spin."
        self.last_payout = 0
        self.is_rolling = False
        import os
        self.base_path = "./graphics/"
        self.current_image = discord.File(os.path.join(self.base_path, "SlotMachine.webp"), filename="slots.webp")
        self.refresh_buttons()

    def refresh_buttons(self):
        self.clear_items()
        balance, _, _, _ = self.db.get_user_data(self.user_id)
        bets = [100, 500, 1000, 2000]
        
        # Determine current bet validity
        if self.bet > balance and balance > 0:
            self.bet = balance # Auto-adjust to max possible if not enough
            
        for amount in bets:
            if balance >= amount:
                style = discord.ButtonStyle.success if amount >= 1000 else discord.ButtonStyle.secondary
                btn = ui.Button(label=f"Bet {amount}", style=style)
                btn.callback = self.make_bet_callback(amount)
                self.add_item(btn)
                
        spin_btn = ui.Button(label="Spin", style=discord.ButtonStyle.success, row=1)
        spin_btn.callback = self.spin_callback
        self.add_item(spin_btn)

        cash_out_btn = ui.Button(label="Cash Out", style=discord.ButtonStyle.danger, row=1)
        cash_out_btn.callback = self.cash_out_callback
        self.add_item(cash_out_btn)

    def make_bet_callback(self, amount):
        async def callback(interaction: discord.Interaction):
            await self.set_bet(interaction, amount)
        return callback

    def create_embed(self):
        currency = self.db.get_setting("currency_name", "Coins")
        balance, _, _, _ = self.db.get_user_data(self.user_id)
        embed = discord.Embed(title="Hidden Fortune", color=COLOR_PRIMARY)
        
        jackpot = int(self.db.get_setting("vault_jackpot", 5000))
        c_emoji = self.db.get_setting("currency_emoji", ":WanderCoin:")
        
        # Build description with requested wording
        desc = (
            f"**Treasure Vault:** {jackpot} {c_emoji} {currency}\n"
            f"**Your Stash:** {balance} {currency}\n\n"
            f"**Fortune Result:** {self.status}\n\n"
            f"**Spins:** {self.spins}\n"
            f"**Total bet:** {self.total_bet} {c_emoji}\n"
            f"**Total won:** {self.total_won} {c_emoji}\n\n"
        )
        
        if self.last_payout > 0:
            desc += f"**Last claim:** {self.last_payout} {c_emoji}\n"
        
        desc += "*(timer - 5 mins)*"
        embed.description = desc
        
        embed.set_footer(text="Only one player can use the slot machine at a time — please wait for your turn.")
        
        gif_or_png = "slots.gif" if self.is_rolling else "slots.webp"
        embed.set_image(url=f"attachment://{gif_or_png}")
        return embed

    async def update_view(self, interaction):
        self.refresh_buttons()
        embed = self.create_embed()
        if interaction.response.is_done():
            await interaction.edit_original_response(embed=embed, view=self, attachments=[self.current_image])
        else:
            await interaction.response.edit_message(embed=embed, view=self, attachments=[self.current_image])

    async def set_bet(self, interaction: discord.Interaction, amount: int):
        if interaction.user.id != self.user_id:
            return await interaction.response.send_message("This game is not for you.", ephemeral=True)
        if self.is_rolling:
            return await interaction.response.send_message("Wait for the current spin to finish!", ephemeral=True)
        self.bet = amount
        self.status = f"Bet set to {self.bet}. Ready to spin."
        import os
        self.current_image = discord.File(os.path.join(self.base_path, "SlotMachine.webp"), filename="slots.webp")
        await self.update_view(interaction)

    async def spin_callback(self, interaction: discord.Interaction):
        try:
            if interaction.user.id != self.user_id:
                return await interaction.response.send_message("This game is not for you.", ephemeral=True)
            if self.is_rolling:
                return await interaction.response.send_message("Already spinning!", ephemeral=True)
            balance, _, _, _ = self.db.get_user_data(self.user_id)
            if balance < self.bet:
                return await interaction.response.send_message("Insufficient funds for this bet. Pick a lower amount or cash out.", ephemeral=True)
            self.is_rolling = True
            
            # Refresh lock
            self.cog.hf_lock_time = datetime.datetime.utcnow() + datetime.timedelta(minutes=5)
            
            self.db.update_balance(self.user_id, -self.bet)
            self.total_bet += self.bet
            self.spins += 1
            self.status = "Rolling..."
            import os
            self.current_image = discord.File(os.path.join(self.base_path, "SlotMachineRolling.gif"), filename="slots.gif")
            await interaction.response.defer()
            await self.update_view(interaction)
            await asyncio.sleep(4.5)
            symbols = ["🪙", "💵", "💰", "💎"]
            reels = random.choices(symbols, weights=[50, 30, 15, 5], k=3)
            counts = {s: reels.count(s) for s in set(reels)}
            payout = 0
            img_name = "SlotMachineLost.png"
            jackpot = int(self.db.get_setting("vault_jackpot", 5000))
            
            if 3 in counts.values():
                s = [k for k, v in counts.items() if v == 3][0]
                if s == "💎": 
                    payout = jackpot
                    self.db.set_setting("vault_jackpot", 5000)
                    img_name = "SlotMachineDiamond.png"
                elif s == "💰": 
                    payout = int(self.bet * 5.0)
                    img_name = "SlotMachineCoinBag.png"
                elif s == "💵": 
                    payout = int(self.bet * 3.0)
                    img_name = "SlotMachineCash.png"
                elif s == "🪙": 
                    payout = int(self.bet * 2.5)
                    img_name = "SlotMachineCoin.png"
            elif 2 in counts.values():
                s = [k for k, v in counts.items() if v == 2][0]
                if s == "💎": payout = int(self.bet * 2.0); img_name = "SlotMachineDiamond.png"
                elif s == "💰": payout = int(self.bet * 1.75); img_name = "SlotMachineCoinBag.png"
                elif s == "💵": payout = int(self.bet * 1.50); img_name = "SlotMachineCash.png"
                elif s == "🪙": payout = int(self.bet * 1.25); img_name = "SlotMachineCoin.png"
                
            self.last_payout = payout
            if payout > 0:
                self.db.update_balance(self.user_id, payout)
                self.total_won += payout
                c_emoji = self.db.get_setting('currency_emoji', ':WanderCoin:')
                self.status = f"You won {payout} {c_emoji} {self.db.get_setting('currency_name', 'Coins')}!"
            else:
                self.db.set_setting("vault_jackpot", jackpot + self.bet)
                self.status = f"No match. {self.bet} added to Vault!"
            self.current_image = discord.File(os.path.join(self.base_path, img_name), filename="slots.webp")
            self.is_rolling = False
            await self.update_view(interaction)
        except Exception as e:
            print(f"[ERROR] Spin failed: {e}")
            import traceback
            traceback.print_exc()
            self.is_rolling = False
            try:
                await interaction.followup.send(f"An error occurred while spinning: {e}", ephemeral=True)
            except:
                pass

    async def cash_out_callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.user_id:
            return await interaction.response.send_message("This game is not for you.", ephemeral=True)
        if self.is_rolling:
            return await interaction.response.send_message("Wait for the current spin to finish!", ephemeral=True)
        self.stop()
        if self.cog.active_hf_player == self.user_id:
            self.cog.active_hf_player = None
        self.status = "Cashed Out."
        import os
        self.current_image = discord.File(os.path.join(self.base_path, "SlotMachine.webp"), filename="slots.webp")
        self.refresh_buttons()
        for x in self.children:
            x.disabled = True
        embed = self.create_embed()
        await interaction.response.edit_message(embed=embed, view=self, attachments=[self.current_image])

    async def on_timeout(self):
        if self.cog.active_hf_player == self.user_id:
            self.cog.active_hf_player = None

class Banker(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.db = bot.db
        self.active_hf_player = None
        self.hf_lock_time = None


    def create_embed(self, title=None, description=None, color=COLOR_PRIMARY, thumbnail=None):
        """Helper to create a beautiful consistent embed"""
        embed = discord.Embed(title=title, description=description, color=color)
        if thumbnail:
            embed.set_thumbnail(url=thumbnail)
        return embed

    def get_currency_name(self):
        return self.db.get_setting('currency_name', 'Coins')

    def get_currency_emoji(self):
        return self.db.get_setting('currency_emoji', ':WanderCoin:')

    async def is_owner(self, interaction: discord.Interaction):
        """Check if user is server owner, or has the specified owner role"""
        if interaction.user.id == interaction.guild.owner_id:
            return True
        owner_role_id = self.db.get_setting('owner_role_id')
        if owner_role_id and discord.utils.get(interaction.user.roles, id=int(owner_role_id)):
            return True
        return False

    async def is_manager(self, interaction: discord.Interaction):
        """Check if user is owner or has the specified manager role"""
        if await self.is_owner(interaction):
            return True
        manager_role_id = self.db.get_setting('manager_role_id')
        if manager_role_id and discord.utils.get(interaction.user.roles, id=int(manager_role_id)):
            return True
        return False

    async def is_staff(self, interaction: discord.Interaction):
        """Check if user is owner, manager or has any staff roles"""
        if await self.is_manager(interaction):
            return True
        staff_roles = [
            self.db.get_setting('staff_role_1'),
            self.db.get_setting('staff_role_2'),
            self.db.get_setting('staff_role_3')
        ]
        for role_id in staff_roles:
            if role_id and discord.utils.get(interaction.user.roles, id=int(role_id)):
                return True
        if interaction.user.guild_permissions.administrator:
            return True
        return False

    # --- Member Commands ---

    @app_commands.command(name="daily", description="Collect your daily coin reward")
    async def daily(self, interaction: discord.Interaction):
        user_id = interaction.user.id
        balance, last_daily_raw, _, _ = self.db.get_user_data(user_id)
        now = datetime.datetime.utcnow()
        if last_daily_raw:
            last_daily = datetime.datetime.fromisoformat(last_daily_raw)
            if (now - last_daily).total_seconds() < 86400:
                diff = datetime.timedelta(seconds=86400 - (now - last_daily).total_seconds())
                hours, remainder = divmod(diff.seconds, 3600)
                minutes, _ = divmod(remainder, 60)
                embed = self.create_embed(description=f"Your daily reward is still on cooldown!\nCome back in {hours}h {minutes}m.", color=COLOR_WARNING)
                return await interaction.response.send_message(embed=embed, ephemeral=True)

        reward = int(self.db.get_setting('daily_reward', 200))
        self.db.update_balance(user_id, reward)
        self.db.update_daily_cooldown(user_id)
        
        currency = self.get_currency_name()
        c_emoji = self.get_currency_emoji()
        embed = self.create_embed(
            description=f"You collected your daily reward of **{reward}** {c_emoji} {currency}!",
            color=COLOR_SUCCESS
        )
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="stash", description="Check your coins & items")
    async def stash(self, interaction: discord.Interaction):
        user_id = interaction.user.id
        balance, _, _, _ = self.db.get_user_data(user_id)
        inventory = self.db.get_inventory(user_id)
        currency = self.get_currency_name()
        embed = self.create_embed(title=f"{interaction.user.name}'s Vault", color=COLOR_PRIMARY)
        embed.add_field(name="Coins", value=f"{balance} {currency}", inline=False)
        if inventory:
            items_text = [f"{item} (x{qty})" for item, qty in inventory]
            embed.add_field(name="Inventory", value="\n".join(items_text), inline=False)
        else:
            embed.add_field(name="Inventory", value="Empty", inline=False)
        await interaction.response.send_message(embed=embed, ephemeral=False)

    @app_commands.command(name="shop", description="Explore and purchase items")
    async def shop(self, interaction: discord.Interaction):
        items = self.db.get_shop_items()
        currency = self.get_currency_name()
        
        if not items:
            embed = self.create_embed(description="The vault shop is currently empty.", color=COLOR_WARNING)
            return await interaction.response.send_message(embed=embed, ephemeral=False)
            
        desc = "Use the dropdown below to purchase **1x** of an item. Run `/shop` again to purchase additional items."
        embed = self.create_embed(title="Shop — Purchase Items", description=desc, color=COLOR_PRIMARY)
        
        if self.bot.user.avatar:
            embed.set_thumbnail(url=self.bot.user.avatar.url)
            
        items_list = ""
        for item, price in items:
            items_list += f"**{item}** — **{price}** {currency}\n"
        embed.add_field(name="Items", value=items_list, inline=False)
        
        view = ShopView(self.db, items, currency, interaction.user.id)
        await interaction.response.send_message(embed=embed, view=view, ephemeral=False)

    async def _show_leaderboard(self, interaction: discord.Interaction, title="Vault Leaderboard"):
        richest = self.db.get_richest(10)
        currency = self.get_currency_name()
        if not richest:
            embed = self.create_embed(description="No records found.", color=COLOR_WARNING)
            return await interaction.response.send_message(embed=embed, ephemeral=True)
        board = ""
        for i, (uid, bal) in enumerate(richest, 1):
            board += f"{i}. <@{uid}> - {bal} {currency}\n"
        embed = self.create_embed(title=title, description=board, color=COLOR_PRIMARY)
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="top-stash", description="See who’s leading the vault")
    async def top_stash(self, interaction: discord.Interaction):
        await self._show_leaderboard(interaction, "Vault Leaderboard")

    @app_commands.command(name="luckyhands-leaderboard", description="View top card players")
    async def luckyhands_leaderboard(self, interaction: discord.Interaction):
        await self._show_leaderboard(interaction, "Card Player Leaderboard")

    @app_commands.command(name="luckyhands", description="Test your luck in Lucky Hands (Poker game)")
    async def luckyhands(self, interaction: discord.Interaction):
        user_id = interaction.user.id
        _, _, last_dice_raw, _ = self.db.get_user_data(user_id)
        now = datetime.datetime.utcnow()
        if last_dice_raw:
            last_dice = datetime.datetime.fromisoformat(last_dice_raw)
            if (now - last_dice).total_seconds() < 3600:
                diff = datetime.timedelta(seconds=3600 - (now - last_dice).total_seconds())
                minutes, seconds = divmod(diff.seconds, 60)
                embed = self.create_embed(description=f"You can draw a lucky hand once per hour.\nCome back in {minutes}m {int(seconds)}s.", color=COLOR_WARNING)
                return await interaction.response.send_message(embed=embed, ephemeral=True)
        
        suits = ['♠', '♥', '♦', '♣']
        ranks = ['2', '3', '4', '5', '6', '7', '8', '9', '10', 'J', 'Q', 'K', 'A']
        deck = [(r, s) for r in ranks for s in suits]
        hand = random.sample(deck, 5)
        
        rank_values = {'2':2, '3':3, '4':4, '5':5, '6':6, '7':7, '8':8, '9':9, '10':10, 'J':11, 'Q':12, 'K':13, 'A':14}
        hand_ranks = [rank_values[r] for r, s in hand]
        hand_suits = [s for r, s in hand]
        
        hand_ranks.sort(reverse=True)
        is_flush = len(set(hand_suits)) == 1
        
        is_straight = False
        if len(set(hand_ranks)) == 5:
            if hand_ranks[0] - hand_ranks[4] == 4:
                is_straight = True
            elif hand_ranks == [14, 5, 4, 3, 2]:
                is_straight = True
                
        rank_counts = {r: hand_ranks.count(r) for r in set(hand_ranks)}
        counts = sorted(rank_counts.values(), reverse=True)
        
        base_payout = 10
        hand_name = "High Card"
        
        if is_flush and is_straight:
            if 14 in hand_ranks and 13 in hand_ranks:
                hand_name = "Royal Flush"
                base_payout = int(self.db.get_setting("lh_royal_flush", 5000))
            else:
                hand_name = "Straight Flush"
                base_payout = int(self.db.get_setting("lh_straight_flush", 2500))
        elif counts == [4, 1]:
            hand_name = "Four of a Kind"
            base_payout = int(self.db.get_setting("lh_four_of_a_kind", 800))
        elif counts == [3, 2]:
            hand_name = "Full House"
            base_payout = int(self.db.get_setting("lh_full_house", 300))
        elif is_flush:
            hand_name = "Flush"
            base_payout = int(self.db.get_setting("lh_flush", 200))
        elif is_straight:
            hand_name = "Straight"
            base_payout = int(self.db.get_setting("lh_straight", 150))
        elif counts == [3, 1, 1]:
            hand_name = "Three of a Kind"
            base_payout = int(self.db.get_setting("lh_three_of_a_kind", 100))
        elif counts == [2, 2, 1]:
            hand_name = "Two Pair"
            base_payout = int(self.db.get_setting("lh_two_pair", 50))
        elif counts == [2, 1, 1, 1]:
            hand_name = "One Pair"
            base_payout = int(self.db.get_setting("lh_one_pair", 20))
        else:
            hand_name = "High Card"
            base_payout = int(self.db.get_setting("lh_high_card", 10))
        
        payout = base_payout
        
        self.db.update_balance(user_id, payout)
        self.db.update_dice_cooldown(user_id)
        currency = self.get_currency_name()
        
        cards_str = " | ".join([f"**{r}{s}**" for r, s in hand])
        desc = (
            f"**Your Hand:**\n{cards_str}\n\n"
            f"**Result:** {hand_name}\n"
            f"**Payout:** You earned {payout} {currency}!"
        )
        
        embed = self.create_embed(title="Lucky Hands Result", description=desc, color=COLOR_SUCCESS)
        
        import os
        file = discord.File(os.path.join("./graphics/", "LuckyHands.png"), filename="luckyhands.png")
        embed.set_image(url="attachment://luckyhands.png")
        
        await interaction.response.send_message(embed=embed, file=file)

    @app_commands.command(name="hiddenfortune", description="Spin for surprises in Hidden Fortune (Slots game)")
    async def hiddenfortune(self, interaction: discord.Interaction):
        try:
            now = datetime.datetime.utcnow()
            user_id = interaction.user.id
            if self.active_hf_player and self.hf_lock_time:
                if now < self.hf_lock_time:
                    if self.active_hf_player != user_id:
                        return await interaction.response.send_message("Only one player can use the slot machine at a time — please wait for your turn.", ephemeral=True)
                else:
                    self.active_hf_player = None
                    
            row = self.db.get_user_data(user_id)
            if len(row) > 3 and row[3]:
                last_hf = datetime.datetime.fromisoformat(row[3])
                if (now - last_hf).total_seconds() < 3600:
                    diff = datetime.timedelta(seconds=3600 - (now - last_hf).total_seconds())
                    minutes, seconds = divmod(diff.seconds, 60)
                    embed = self.create_embed(description=f"You can spin the Hidden Fortune once per hour.\nCome back in {minutes}m {int(seconds)}s.", color=COLOR_WARNING)
                    return await interaction.response.send_message(embed=embed, ephemeral=True)
            
            self.db.update_hf_cooldown(user_id)
            self.active_hf_player = user_id
            self.hf_lock_time = now + datetime.timedelta(minutes=5)
            
            view = HiddenFortuneView(self.bot, user_id, self)
            embed = view.create_embed()
            await interaction.response.send_message(embed=embed, view=view, file=view.current_image)
        except Exception as e:
            print(f"[ERROR] Hidden fortune spawn failed: {e}")
            import traceback
            traceback.print_exc()
            if not interaction.response.is_done():
                await interaction.response.send_message("Failed to open Hidden Fortune.", ephemeral=True)

    @app_commands.command(name="blackjack", description="Play a game of Blackjack")
    async def blackjack(self, interaction: discord.Interaction, bet: int):
        if bet <= 0:
            return await interaction.response.send_message("Bet must be positive.", ephemeral=True)
        user_id = interaction.user.id
        balance, _, _, _ = self.db.get_user_data(user_id)
        if balance < bet:
            return await interaction.response.send_message("Insufficient coins.", ephemeral=True)
        
        # Defer first because image generation can be slow
        await interaction.response.defer()
        
        try:
            # Deduct bet upfront
            self.db.update_balance(user_id, -bet)
            
            print(f"[DEBUG] Spawning Blackjack game for user {user_id} with bet {bet}")
            view = BlackjackView(self.bot, user_id, bet)
            file = view.create_blackjack_image()
            embed = view.create_game_embed()
            await interaction.followup.send(embed=embed, view=view, file=file)
            print("[DEBUG] Blackjack game spawned successfully")
        except Exception as e:
            print(f"[ERROR] Blackjack command failed: {e}")
            import traceback
            traceback.print_exc()
            await interaction.followup.send("An error occurred while starting the game.", ephemeral=True)

    @app_commands.command(name="hiddenfortunehelp", description="Learn how hidden fortune works")
    async def hiddenfortunehelp(self, interaction: discord.Interaction):
        currency = self.get_currency_name()
        rules = (
            f"**3-of-a-kind (Jackpot)**\n"
            f"💎 💎 💎: Vault Jackpot!\n"
            f"💰 💰 💰: bet * 15\n"
            f"💵 💵 💵: bet * 10\n"
            f"🪙 🪙 🪙: bet * 5\n\n"
            f"**2-of-a-kind (Pair)**\n"
            f"💎 💎: bet * 8\n"
            f"💰 💰: bet * 5\n"
            f"💵 💵: bet * 3\n"
            f"🪙 🪙: bet * 2\n\n"
            f"Jackpot increases when you lose!"
        )
        embed = self.create_embed(title="Hidden Fortune Rules", description=rules, color=COLOR_PRIMARY)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    # --- Staff Commands ---

    @app_commands.command(name="give-coins", description="Give coins to a member")
    async def give_coins(self, interaction: discord.Interaction, member: discord.Member, amount: int):
        if not await self.is_staff(interaction):
            return await interaction.response.send_message("Access Denied.", ephemeral=True)
        self.db.update_balance(member.id, amount)
        currency = self.get_currency_name()
        c_emoji = self.get_currency_emoji()
        embed = self.create_embed(description=f"{c_emoji} Transferred {amount} {currency} to {member.mention}.", color=COLOR_SUCCESS)
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="give-item", description="Give item to a member")
    async def give_item(self, interaction: discord.Interaction, member: discord.Member):
        if not await self.is_staff(interaction):
            return await interaction.response.send_message("Access Denied.", ephemeral=True)
            
        items = self.db.get_shop_items()
        if not items:
            return await interaction.response.send_message("Bot inventory (shop) is empty.", ephemeral=True)
            
        view = GiveItemView(self.db, items, member)
        await interaction.response.send_message(f"Select an item to give to {member.mention}:", view=view, ephemeral=True)

    @app_commands.command(name="remove-coins", description="Remove coins from a member")
    async def remove_coins(self, interaction: discord.Interaction, member: discord.Member, amount: int):
        if not await self.is_staff(interaction):
            return await interaction.response.send_message("Access Denied.", ephemeral=True)
        self.db.update_balance(member.id, -amount)
        currency = self.get_currency_name()
        c_emoji = self.get_currency_emoji()
        embed = self.create_embed(description=f"{c_emoji} Removed {amount} {currency} from {member.mention}.", color=COLOR_ERROR)
        await interaction.response.send_message(embed=embed)

    async def inventory_autocomplete(self, interaction: discord.Interaction, current: str):
        member_id = interaction.namespace.member
        if not member_id:
            return []
        try:
            inv = self.db.get_inventory(int(member_id))
            choices = []
            for item_name, qty in inv:
                if current.lower() in item_name.lower():
                    choices.append(app_commands.Choice(name=f"{item_name} (x{qty})", value=item_name))
            return choices[:25]
        except:
            return []

    @app_commands.command(name="remove-item", description="Remove an item from a member")
    @app_commands.autocomplete(item=inventory_autocomplete)
    async def remove_item(self, interaction: discord.Interaction, member: discord.Member, item: str):
        if not await self.is_staff(interaction):
            return await interaction.response.send_message("Access Denied.", ephemeral=True)
        self.db.remove_item(member.id, item)
        embed = self.create_embed(description=f"Removed {item} from {member.mention}'s stash.", color=COLOR_ERROR)
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="reset-play", description="Reset cooldowns for a member")
    @app_commands.choices(game=[
        app_commands.Choice(name="Daily Reward", value="daily"),
        app_commands.Choice(name="Lucky Hands", value="luckyhands"),
        app_commands.Choice(name="Hidden Fortune", value="hiddenfortune"),
        app_commands.Choice(name="All Games", value="all")
    ])
    async def reset_play(self, interaction: discord.Interaction, member: discord.Member, game: str):
        if not await self.is_staff(interaction):
            return await interaction.response.send_message("Access Denied.", ephemeral=True)
        self.db.reset_cooldowns(member.id, game)
        embed = self.create_embed(description=f"Reset {game} cooldowns for {member.mention}.", color=COLOR_SUCCESS)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="shop-add-item", description="Add new items into the shop")
    async def shop_add_item(self, interaction: discord.Interaction, item: str, price: int):
        if not await self.is_manager(interaction):
            return await interaction.response.send_message("Access Denied.", ephemeral=True)
        self.db.add_shop_item(item, price)
        embed = self.create_embed(description=f"Added {item} to shop for {price}.", color=COLOR_SUCCESS)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    async def shop_item_autocomplete(self, interaction: discord.Interaction, current: str):
        items = self.db.get_shop_items()
        choices = []
        for item_name, _ in items:
            if current.lower() in item_name.lower():
                choices.append(app_commands.Choice(name=item_name, value=item_name))
        return choices[:25]

    @app_commands.command(name="shop-remove-item", description="Remove items from the shop")
    @app_commands.autocomplete(item=shop_item_autocomplete)
    async def shop_remove_item(self, interaction: discord.Interaction, item: str):
        if not await self.is_manager(interaction):
            return await interaction.response.send_message("Access Denied.", ephemeral=True)
        self.db.remove_shop_item(item)
        embed = self.create_embed(description=f"Removed {item} from shop.", color=COLOR_ERROR)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    # --- Configuration ---

    @app_commands.command(name="bump-rewards", description="Configure bump rewards (Owner only)")
    async def bump_rewards(self, interaction: discord.Interaction, channel: discord.TextChannel, amount: int):
        if not await self.is_owner(interaction):
            return await interaction.response.send_message("Owner only.", ephemeral=True)
        self.db.add_reward('bump', channel.id, amount, is_category=False)
        embed = self.create_embed(description=f"Bump reward set to {amount} for {channel.mention}.", color=COLOR_SUCCESS)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="boost-rewards", description="Configure boost rewards (Owner only)")
    async def boost_rewards(self, interaction: discord.Interaction, channel: discord.TextChannel, amount: int):
        if not await self.is_owner(interaction):
            return await interaction.response.send_message("Owner only.", ephemeral=True)
        self.db.add_reward('boost', channel.id, amount, is_category=False)
        embed = self.create_embed(description=f"Boost reward set to {amount} for {channel.mention}.", color=COLOR_SUCCESS)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    rumble_rewards = app_commands.Group(name="rumble-rewards", description="Configure rumble rewards (Owner only)")

    @rumble_rewards.command(name="channel", description="Set rumble rewards for a channel")
    async def rumble_channel(self, interaction: discord.Interaction, channel: discord.TextChannel, amount: int):
        if not await self.is_owner(interaction):
            return await interaction.response.send_message("Owner only.", ephemeral=True)
        self.db.add_reward('rumble', channel.id, amount, is_category=False)
        embed = self.create_embed(description=f"Rumble reward set to {amount} for {channel.mention}.", color=COLOR_SUCCESS)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @rumble_rewards.command(name="category", description="Set rumble rewards for a category")
    async def rumble_category(self, interaction: discord.Interaction, category: discord.CategoryChannel, amount: int):
        if not await self.is_owner(interaction):
            return await interaction.response.send_message("Owner only.", ephemeral=True)
        self.db.add_reward('rumble', category.id, amount, is_category=True)
        embed = self.create_embed(description=f"Rumble reward set to {amount} for category {category.name}.", color=COLOR_SUCCESS)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    lh_rewards = app_commands.Group(name="luckyhands-rewards", description="Configure lucky hands rewards (Owner only)")

    @lh_rewards.command(name="set", description="Set lucky hands base payout for a specific hand")
    @app_commands.choices(hand=[
        app_commands.Choice(name="Royal Flush", value="royal_flush"),
        app_commands.Choice(name="Straight Flush", value="straight_flush"),
        app_commands.Choice(name="Four of a Kind", value="four_of_a_kind"),
        app_commands.Choice(name="Full House", value="full_house"),
        app_commands.Choice(name="Flush", value="flush"),
        app_commands.Choice(name="Straight", value="straight"),
        app_commands.Choice(name="Three of a Kind", value="three_of_a_kind"),
        app_commands.Choice(name="Two Pair", value="two_pair"),
        app_commands.Choice(name="One Pair", value="one_pair"),
        app_commands.Choice(name="High Card", value="high_card"),
    ])
    async def lh_set(self, interaction: discord.Interaction, hand: str, payout: int):
        if not await self.is_owner(interaction):
            return await interaction.response.send_message("Owner only.", ephemeral=True)
        self.db.set_setting(f'lh_{hand}', payout)
        embed = self.create_embed(description=f"Lucky Hands payout for '{hand}' set to {payout}.", color=COLOR_SUCCESS)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="rewards-list", description="View rewards list")
    async def rewards_list(self, interaction: discord.Interaction):
        if not await self.is_owner(interaction):
            return await interaction.response.send_message("Owner only.", ephemeral=True)
        rewards = self.db.get_rewards()
        if not rewards:
            return await interaction.response.send_message("No rewards configured.", ephemeral=True)
        text = ""
        for rtype, tid, amt, is_cat in rewards:
            target = f"Category: {tid}" if is_cat else f"Channel: <#{tid}>"
            text += f"{rtype.capitalize()}: {target} - {amt}\n"
        embed = self.create_embed(title="Configured Rewards", description=text, color=COLOR_PRIMARY)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="setup", description="Adjust vault settings")
    async def setup(self, 
        interaction: discord.Interaction, 
        currency_name: str = None, 
        currency_emoji: str = None,
        daily_amount: int = None,
        owner_role: discord.Role = None,
        community_manager_role: discord.Role = None,
        staff_role_1: discord.Role = None,
        staff_role_2: discord.Role = None,
        staff_role_3: discord.Role = None
    ):
        if not interaction.user.guild_permissions.administrator:
             return await interaction.response.send_message("Admin only.", ephemeral=True)
        updates = []
        if currency_name:
            self.db.set_setting('currency_name', currency_name)
            updates.append(f"Currency: {currency_name}")
        if currency_emoji:
            self.db.set_setting('currency_emoji', currency_emoji)
            updates.append(f"Currency Emoji: {currency_emoji}")
        if daily_amount:
            self.db.set_setting('daily_reward', daily_amount)
            updates.append(f"Daily: {daily_amount}")
        if owner_role:
            self.db.set_setting('owner_role_id', owner_role.id)
            updates.append(f"Owner Role: {owner_role.name}")
        if community_manager_role:
            self.db.set_setting('manager_role_id', community_manager_role.id)
            updates.append(f"Manager Role: {community_manager_role.name}")
        if staff_role_1:
            self.db.set_setting('staff_role_1', staff_role_1.id)
            updates.append(f"Staff 1: {staff_role_1.name}")
        if staff_role_2:
            self.db.set_setting('staff_role_2', staff_role_2.id)
            updates.append(f"Staff 2: {staff_role_2.name}")
        if staff_role_3:
            self.db.set_setting('staff_role_3', staff_role_3.id)
            updates.append(f"Staff 3: {staff_role_3.name}")
        if not updates:
            return await interaction.response.send_message("No settings provided.", ephemeral=True)
        embed = self.create_embed(title="Vault Settings Updated", description="\n".join(updates), color=COLOR_SUCCESS)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="help", description="Show vault commands")
    async def help_command(self, interaction: discord.Interaction):
        is_staff_user = await self.is_staff(interaction)
        
        member_commands = (
            "**Member Commands**\n"
            "`/daily` - Collect your daily coin reward\n"
            "`/stash` - Check your coins & items\n"
            "`/shop` - Explore available items\n"
            "`/top-stash` - See who is leading the vault\n\n"
            
            "`/blackjack bet` - Play a game of Blackjack\n"
            "`/luckyhands` - Test your luck in Lucky Hands\n"
            "`/luckyhands-leaderboard` - View top card players\n\n"
            
            "`/hiddenfortune` - Spin for surprises in Hidden Fortune\n"
            "`/hiddenfortunehelp` - Learn how hidden fortune works\n"
        )
        
        staff_commands = (
            "\n"
            "**Staff Commands**\n"
            "`/bump-rewards` - Configure bump rewards\n"
            "`/boost-rewards` - Configure boost rewards\n"
            "`/rumble-rewards channel` - Configure rumble channel rewards\n"
            "`/rumble-rewards category` - Configure rumble category rewards\n"
            "`/luckyhands-rewards set` - Set multiplier\n"
            "`/rewards-list` - View rewards list\n\n"
            
            "`/shop-add-item` - Add new items into the shop\n"
            "`/shop-remove-item` - Remove items from the shop\n\n"
            
            "`/give-coins` - Give coins to a member\n"
            "`/give-item` - Give item to a member\n"
            "`/remove-coins` - Remove coins from a member\n"
            "`/remove-item` - Remove an item from a member\n"
            "`/reset-play` - Reset play cooldowns for a member\n\n"
            
            "`/setup` - Adjust vault settings"
        )
        
        try:
            is_staff_user = await self.is_staff(interaction)
        except Exception:
            is_staff_user = False

        help_text = member_commands
        if is_staff_user:
            help_text += staff_commands

        embed = self.create_embed(title="Hideaway Vault Help", description=help_text)
        await interaction.response.send_message(embed=embed, ephemeral=is_staff_user)

async def setup(bot):
    await bot.add_cog(Banker(bot))
