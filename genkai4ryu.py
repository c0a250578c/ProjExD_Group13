import functools
import glob
import math
import os
import random
import sys
import pygame as pg


WIDTH = 1100  # ゲームウィンドウの幅
HEIGHT = 650  # ゲームウィンドウの高さ
FPS = 50  # 1秒あたりのフレーム数
TILE = 40  # 地面や足場のタイル1枚の大きさ
GROUND_Y = 530  # 高さ0の地面の表面のy座標
GRAVITY = 1  # 1フレームごとに増える落下速度
MAX_FALL = 18  # 落下速度の上限
COURSE_TIME = 240  # コースの制限時間（秒）
FIRST_CREDIT = 1  # 最初に持っている単位（残機）の数
COIN_PER_CREDIT = 100  # 1単位と交換されるコインの枚数

WHITE = (255, 255, 255)
BLACK = (26, 26, 26)
BLUE = (0, 23, 193)
SKY = (217, 230, 255)

os.chdir(os.path.dirname(os.path.abspath(__file__)))


# ============================================================
# コースのデータ
# ============================================================
CHUNK_WIDTH = 1200  # コースの部品1つの幅

# コースの部品．xは部品の左端からの距離，高さは高さ0の地面からの距離で書く
#   ground：（左端のx，右端のx，地面の高さ）　書いていない範囲は穴になる
#   block ：（左端のx，上面の高さ，幅）　空中の足場
#   coin  ：（左端のx，高さ，枚数）　横に40間隔で並べる
#   credit：（x，高さ）　落ちている単位
#   enemy ：x　見本の敵が立つ場所
CHUNKS: dict[str, dict[str, list]] = {
    "広場": {
        "ground": [(0, 1200, 0)],
        "coin": [(700, 40, 5)],
    },
    "平地": {
        "ground": [(0, 1200, 0)],
        "coin": [(260, 40, 4), (560, 150, 4)],
        "enemy": [900],
    },
    "段差": {
        "ground": [(0, 400, 0), (400, 800, 80), (800, 1200, 0)],
        "coin": [(460, 120, 6)],
        "enemy": [720],
    },
    "穴": {
        "ground": [(0, 520, 0), (640, 1200, 0)],
        "coin": [(520, 160, 4), (840, 40, 4)],
        "enemy": [1100],
    },
    "二つの穴": {
        "ground": [(0, 360, 0), (480, 760, 0), (880, 1200, 0)],
        "coin": [(360, 160, 4), (760, 160, 4)],
    },
    "足場": {
        "ground": [(0, 1200, 0)],
        "block": [(280, 140, 200), (560, 280, 240)],
        "coin": [(300, 180, 4), (580, 320, 6)],
        "enemy": [1040],
    },
    "階段": {
        "ground": [(0, 280, 0), (280, 480, 80), (480, 720, 160), (720, 920, 80), (920, 1200, 0)],
        "coin": [(520, 200, 5)],
        "enemy": [860],
    },
    "広い穴": {
        "ground": [(0, 400, 0), (880, 1200, 0)],
        "block": [(480, 40, 120), (680, 40, 120)],
        "coin": [(500, 90, 3), (700, 90, 3)],
    },
    "高い所の単位": {
        "ground": [(0, 1200, 0)],
        "block": [(200, 140, 120), (400, 280, 120), (720, 280, 80)],
        "coin": [(220, 180, 3), (420, 320, 3)],
        "credit": [(760, 310)],
        "enemy": [1000],
    },
}

# 区間ごとの部品の並び．各区間の最初の部品は，建物を置くので必ず「広場」にする
# 部品は全部で37個．止まらずに走ると，約3分で教授室に着く
COURSE: list[list[str]] = [
    ["広場", "平地", "段差", "平地", "穴", "足場", "平地", "段差", "穴",
     "階段", "平地", "二つの穴", "高い所の単位", "段差", "足場", "穴", "平地", "広い穴"],  # 正門→学務課
    ["広場", "平地", "二つの穴", "足場", "階段", "穴"],  # 学務課→IKEAラウンジ
    ["広場", "広い穴", "段差", "二つの穴", "平地", "足場"],  # IKEAラウンジ→図書館
    ["広場", "階段", "高い所の単位", "広い穴", "穴", "二つの穴", "広場"],  # 図書館→教授室
]
PLACES = ["正門", "学務課", "IKEAラウンジ", "図書館"]  # 各区間の始まりにある場所
CHECKPOINT = "学務課"  # 中間地点にする場所（ここだけ）


# ============================================================
# 画像・文字・音の関数
# ============================================================
@functools.lru_cache(maxsize=None)
def load_image(name: str, height: int | None = None) -> pg.Surface:
    """
    figフォルダの画像を読み込む関数．同じ画像は2回目から読み込みを省く
    引数1 name：拡張子を除いた画像ファイル名
    引数2 height：表示する高さ（省略すると元の大きさ．縦横比は変えない）
    戻り値：画像Surface
    """
    img = pg.image.load(f"fig/{name}.png").convert_alpha()
    if height is not None and img.get_height() != height:
        width = round(img.get_width()*height/img.get_height())
        img = pg.transform.smoothscale(img, (width, height))
    return img


@functools.lru_cache(maxsize=None)
def load_font(size: int) -> pg.font.Font:
    """
    日本語フォントを読み込む関数
    引数 size：文字の大きさ
    戻り値：フォント
    """
    return pg.font.Font("font/NotoSansJP-Bold.ttf", size)


def draw_text(screen: pg.Surface, text: str, size: int, center: tuple[int, int],
              color: tuple[int, int, int] = BLACK):
    """
    文字を画面に描く関数
    引数1 screen：画面Surface
    引数2 text：描く文字列
    引数3 size：文字の大きさ
    引数4 center：文字列の中心座標
    引数5 color：文字の色
    """
    img = load_font(size).render(text, True, color)
    screen.blit(img, img.get_rect(center=center))


@functools.lru_cache(maxsize=None)
def load_sounds(name: str) -> list[pg.mixer.Sound]:
    """
    soundフォルダから，名前が合うmp3をすべて読み込む関数
    「name.mp3」のほか，「name_1.mp3」「name_2.mp3」のように番号を付けて複数置ける
    引数 name：番号と拡張子を除いた音声ファイル名
    戻り値：音のリスト（ファイルがないときや，音を出せないPCでは空のリスト）
    """
    if pg.mixer.get_init() is None:
        return []
    paths = glob.glob(f"sound/{name}.mp3") + glob.glob(f"sound/{name}_[0-9]*.mp3")
    return [pg.mixer.Sound(path) for path in paths]


def play_sound(name: str):
    """
    効果音やセリフを鳴らす関数．複数あるときはランダムに1つ選ぶ
    ファイルがまだないときは何もしないので，録音の前でもゲームは動く
    引数 name：番号と拡張子を除いた音声ファイル名
    """
    sounds = load_sounds(name)
    if sounds:
        random.choice(sounds).play()


# ============================================================
# コース・残り時間などの状態
# ============================================================
class Stage:
    """
    横スクロールするコースに関するクラス
    """
    def __init__(self):
        """
        COURSEの並びどおりに部品をつなげて，コース全体を作る
        """
        self.grounds: list[pg.Rect] = []  # 地面
        self.blocks: list[pg.Rect] = []  # 空中の足場
        self.coin_places: list[tuple[int, int]] = []  # コインの中心座標
        self.credit_places: list[tuple[int, int]] = []  # 落ちている単位の中心座標
        self.enemy_places: list[int] = []  # 見本の敵のx座標
        self.place_xs: list[int] = []  # PLACESの各場所のx座標
        self.scroll = 0  # 画面の左端が，コースのどこにあるか

        left = 0  # 次の部品を置くx座標
        for zone in COURSE:
            self.place_xs.append(left)
            for name in zone:
                self.add_chunk(CHUNKS[name], left)
                left += CHUNK_WIDTH
        self.width = left  # コース全体の幅
        self.solids = self.grounds + self.blocks  # 通り抜けられないもの
        self.start_x = 120  # 主人公のスタート地点
        self.goal_x = self.width - 300  # 教授室の扉のx座標
        self.check_x = self.place_xs[PLACES.index(CHECKPOINT)] + 240  # 中間地点（建物の前）のx座標

    def add_chunk(self, chunk: dict[str, list], left: int):
        """
        コースの部品を1つ追加する
        引数1 chunk：CHUNKSに書いた部品
        引数2 left：部品の左端のx座標
        """
        for start, end, high in chunk["ground"]:
            top = GROUND_Y - high
            self.grounds.append(pg.Rect(left+start, top, end-start, HEIGHT-top))
        for x, high, width in chunk.get("block", []):
            self.blocks.append(pg.Rect(left+x, GROUND_Y-high, width, 32))
        for x, high, num in chunk.get("coin", []):
            for i in range(num):
                self.coin_places.append((left+x+20+i*40, GROUND_Y-high))
        for x, high in chunk.get("credit", []):
            self.credit_places.append((left+x, GROUND_Y-high))
        for x in chunk.get("enemy", []):
            self.enemy_places.append(left+x)

    def get_ground_y(self, x: int) -> int:
        """
        指定した場所の地面の高さを調べる
        引数 x：調べる場所のx座標
        戻り値：地面の表面のy座標（穴のときはGROUND_Y）
        """
        for ground in self.grounds:
            if ground.left <= x < ground.right:
                return ground.top
        return GROUND_Y

    def update(self, player: "Player"):
        """
        主人公が画面の左から3分の1に来るように，画面をスクロールさせる
        引数 player：主人公
        """
        self.scroll = player.rect.centerx - WIDTH//3
        self.scroll = max(0, min(self.scroll, self.width-WIDTH))  # コースの外は映さない

    def draw(self, screen: pg.Surface):
        """
        背景，建物，地面，足場のうち，画面に入っているものだけを描く
        引数 screen：画面Surface
        """
        screen.fill(SKY)
        far = self.scroll*3//10  # 遠くの校舎は，ゆっくり動かして奥行きを出す
        for i in range(far//260, (far+WIDTH)//260+1):
            high = 180 + i*70 % 130  # 校舎ごとに高さを変える
            pg.draw.rect(screen, (197, 215, 251), (i*260-far, GROUND_Y-high, 200, high))

        for name, x in zip(PLACES, self.place_xs):
            self.draw_building(screen, name, x+60-self.scroll)
        self.draw_building(screen, "教授室", self.goal_x-180-self.scroll)
        pg.draw.rect(screen, (138, 90, 43), (self.goal_x-45-self.scroll, GROUND_Y-130, 90, 130))

        view = pg.Rect(self.scroll, 0, WIDTH, HEIGHT)
        for rects, top_img, under_img in (
            (self.grounds, load_image("ground"), load_image("soil")),
            (self.blocks, load_image("block"), load_image("block")),
        ):
            for rect in rects:
                part = rect.clip(view)  # 画面に入っている部分だけを取り出す
                if part.width == 0:
                    continue
                first = rect.left + (part.left-rect.left)//TILE*TILE
                for x in range(first, part.right, TILE):
                    screen.blit(top_img, (x-self.scroll, rect.top))
                    for y in range(rect.top+TILE, rect.bottom, TILE):
                        screen.blit(under_img, (x-self.scroll, y))

    def draw_building(self, screen: pg.Surface, name: str, x: int):
        """
        看板の付いた建物を描く
        引数1 screen：画面Surface
        引数2 name：看板に書く場所の名前
        引数3 x：建物の左端の，画面上でのx座標
        """
        if x > WIDTH or x+360 < 0:  # 画面に入っていなければ描かない
            return
        if name == "正門":  # 門だけは，2本の柱にする
            for left in (x, x+310):
                pg.draw.rect(screen, (148, 148, 148), (left, GROUND_Y-320, 50, 320))
        else:
            pg.draw.rect(screen, (242, 242, 242), (x, GROUND_Y-320, 360, 320))
            pg.draw.rect(screen, (118, 118, 118), (x, GROUND_Y-320, 360, 320), 4)
            for i in range(4):  # 窓
                pg.draw.rect(screen, (112, 150, 248), (x+28+i*82, GROUND_Y-220, 56, 56))
        pg.draw.rect(screen, BLUE, (x+20, GROUND_Y-300, 320, 56))  # 看板
        draw_text(screen, name, 32, (x+180, GROUND_Y-272), WHITE)


class Status:
    """
    残り時間，コイン，単位に関するクラス
    """
    def __init__(self):
        """
        ゲーム開始時の状態にする
        """
        self.remain: float = COURSE_TIME  # 残り時間（秒）
        self.coin = 0
        self.credit = FIRST_CREDIT

    def add_coin(self, num: int):
        """
        コインを増やす．100枚集まったら1単位と交換する
        引数 num：増やす枚数
        """
        self.coin += num
        while self.coin >= COIN_PER_CREDIT:
            self.coin -= COIN_PER_CREDIT
            self.credit += 1
            play_sound("credit")

    def lose_coin(self, num: int):
        """
        コインを減らす．0枚より少なくはならない
        引数 num：減らす枚数
        """
        self.coin = max(0, self.coin-num)

    def draw(self, screen: pg.Surface):
        """
        画面の上に，残り時間，コイン，単位，時刻を表示する
        引数 screen：画面Surface
        """
        remain = max(0, math.ceil(self.remain))
        now = 17*60*60 - remain  # 締め切りの17:00から逆算した，ゲーム内の時刻（秒）
        pg.draw.rect(screen, BLUE, (0, 0, WIDTH, 56))
        for x, text in (
            (160, f"提出まで {remain//60}:{remain % 60:02}"),
            (430, f"コイン {self.coin}枚"),
            (660, f"単位 {self.credit}"),
            (910, f"時刻 {now//3600}:{now//60 % 60:02}"),
        ):
            draw_text(screen, text, 28, (x, 28), WHITE)


# ============================================================
# 主人公・敵・アイテム
# ============================================================
class Body(pg.sprite.Sprite):
    """
    重力を受けて動くもの（主人公と敵）の親クラス
    """
    def __init__(self, image: pg.Surface, size: tuple[int, int], midbottom: tuple[int, int]):
        """
        引数1 image：画像Surface
        引数2 size：当たり判定の大きさ（画像の大きさとは別に決められる）
        引数3 midbottom：足もとの中心座標
        """
        super().__init__()
        self.image = image
        self.rect = pg.Rect((0, 0), size)
        self.rect.midbottom = midbottom
        self.vx, self.vy = 0, 0
        self.on_ground = False  # 地面や足場に立っているか
        self.hit_wall = False  # 横の壁にぶつかったか

    def move(self, stage: Stage):
        """
        速度のぶんだけ動かし，地面や足場にめり込んだら押し戻す
        引数 stage：コース
        """
        self.hit_wall = False
        self.rect.x += self.vx
        for i in self.rect.collidelistall(stage.solids):  # 横方向の押し戻し
            if self.vx > 0:
                self.rect.right = stage.solids[i].left
            elif self.vx < 0:
                self.rect.left = stage.solids[i].right
            self.hit_wall = True

        self.on_ground = False
        self.vy = min(self.vy+GRAVITY, MAX_FALL)
        self.rect.y += self.vy
        hits = self.rect.collidelistall(stage.solids)
        for i in hits:  # 縦方向の押し戻し
            if self.vy > 0:  # 落ちてきたとき：上に立つ
                self.rect.bottom = stage.solids[i].top
                self.on_ground = True
            else:  # 跳び上がったとき：頭をぶつける
                self.rect.top = stage.solids[i].bottom
        if hits:  # 地面のつなぎ目では2つに同時に当たるので，全部調べてから速度を0にする
            self.vy = 0

    def draw(self, screen: pg.Surface, scroll: int):
        """
        足もとの位置を合わせて，画像を画面に描く
        引数1 screen：画面Surface
        引数2 scroll：スクロール量
        """
        x, y = self.rect.midbottom
        screen.blit(self.image, self.image.get_rect(midbottom=(x-scroll, y)))


class Player(Body):
    """
    主人公（限界4留大学生）に関するクラス
    """
    height = 90  # 画像を表示する高さ
    jump_power = 20  # ジャンプの強さ
    bounce_power = 14  # 敵を踏んだときに跳ね返る強さ

    def __init__(self, x: int, stage: Stage):
        """
        引数1 x：最初に立つ場所のx座標
        引数2 stage：コース
        """
        self.imgs = {  # 状態と画像の辞書（右向き）
            pose: load_image(f"player_{pose}", self.height)
            for pose in ("stand", "run", "jump", "miss")
        }
        super().__init__(self.imgs["stand"], (40, 88), (x, stage.get_ground_y(x)))
        self.speed = 5  # 走る速さ
        self.dire = +1  # 向き（右：+1／左：-1）
        self.step = 0  # 走った長さ（足を動かすのに使う）
        self.missed = False  # ミスしたか

    def jump(self):
        """
        地面や足場に立っているときだけ，ジャンプする
        """
        if self.on_ground and not self.missed:
            self.vy = -self.jump_power
            self.on_ground = False
            play_sound("jump")

    def is_stomping(self, enemy: "Enemy") -> bool:
        """
        敵を上から踏んでいるかを判定する
        引数 enemy：ぶつかっている敵
        戻り値：踏んでいればTrue，横や下から当たっていればFalse
        """
        return self.vy > 0 and self.rect.bottom <= enemy.rect.centery

    def miss(self):
        """
        ミスした状態にして，上に跳ね上げる
        """
        if not self.missed:
            self.missed = True
            self.vy = -self.jump_power
            self.image = self.imgs["miss"]
            play_sound("miss")

    def update(self, key_lst: list[bool], stage: Stage):
        """
        押下キーに応じて主人公を動かし，状態に合う画像に切り替える
        引数1 key_lst：押下キーの真理値リスト
        引数2 stage：コース
        """
        if self.missed:  # ミスしたあとは，地面をすり抜けて画面の下へ落ちる
            self.vy += GRAVITY
            self.rect.y += self.vy
            return

        self.vx = self.speed*(key_lst[pg.K_RIGHT]-key_lst[pg.K_LEFT])
        self.move(stage)
        self.rect.clamp_ip((0, -HEIGHT, stage.width, HEIGHT*3))  # コースの左右の端で止める
        if self.rect.top > HEIGHT:  # 穴に落ちた
            self.miss()
            return

        if self.vx != 0:
            self.dire = 1 if self.vx > 0 else -1
            self.step += 1
        if not self.on_ground:
            pose = "jump"
        elif self.vx != 0 and self.step//8 % 2 == 0:  # 8フレームごとに足を動かす
            pose = "run"
        else:
            pose = "stand"
        self.image = pg.transform.flip(self.imgs[pose], self.dire < 0, False)


class Enemy(Body):
    """
    敵の親クラス．このままでも，左へ歩いてくる敵として使える
    新しい敵は，このクラスを継承して，変えたい所だけを書き直す
    """
    can_stomp = True  # 踏んで倒せるか

    def __init__(self, name: str, x: int, stage: Stage):
        """
        引数1 name：画像と声のファイル名（fig/name.png と sound/name_番号.mp3）
        引数2 x：最初に立つ場所のx座標
        引数3 stage：コース
        """
        img = load_image(name)
        size = (img.get_width()-20, img.get_height()-10)  # 見た目より少し小さい当たり判定
        super().__init__(img, size, (x, stage.get_ground_y(x)))
        self.name = name
        self.vx = -2
        self.active = False  # 画面に登場したか

    def update(self, stage: Stage, player: Player):
        """
        画面に入ったら声を出して歩き始め，壁にぶつかったら向きを変える
        引数1 stage：コース
        引数2 player：主人公（追いかける敵などで使う）
        """
        if not self.active:
            if self.rect.left > stage.scroll+WIDTH:
                return
            self.active = True
            play_sound(self.name)
        self.move(stage)
        if self.hit_wall:
            self.vx *= -1
        if self.rect.top > HEIGHT or self.rect.right < stage.scroll-WIDTH:
            self.kill()  # 穴に落ちた敵と，はるか後ろの敵は消す

    def stomped(self, player: Player, status: Status):
        """
        踏まれたときの動き
        引数1 player：主人公
        引数2 status：残り時間，コイン，単位
        """
        play_sound("stomp")
        self.kill()

    def touched(self, player: Player, status: Status):
        """
        踏まれずにぶつかったときの動き
        引数1 player：主人公
        引数2 status：残り時間，コイン，単位
        """
        player.miss()


class Item(pg.sprite.Sprite):
    """
    アイテムの親クラス
    新しいアイテムは，このクラスを継承して，takenに効果を書く
    """
    def __init__(self, name: str, center: tuple[int, int]):
        """
        引数1 name：画像ファイル名（fig/name.png）
        引数2 center：中心座標
        """
        super().__init__()
        self.image = load_image(name)
        self.rect = self.image.get_rect(center=center)

    def taken(self, player: Player, status: Status):
        """
        主人公に取られたときの動き．「ゲッツ！！」と言って消える
        引数1 player：主人公
        引数2 status：残り時間，コイン，単位
        """
        play_sound("item")
        self.kill()

    def draw(self, screen: pg.Surface, scroll: int):
        """
        画面に入っているときだけ描く
        引数1 screen：画面Surface
        引数2 scroll：スクロール量
        """
        if scroll-100 < self.rect.centerx < scroll+WIDTH+100:
            screen.blit(self.image, self.rect.move(-scroll, 0))


class Coin(Item):
    """
    コインに関するクラス
    """
    def __init__(self, center: tuple[int, int]):
        """
        引数 center：中心座標
        """
        super().__init__("coin", center)

    def taken(self, player: Player, status: Status):
        """
        コインを1枚増やす
        引数1 player：主人公
        引数2 status：残り時間，コイン，単位
        """
        play_sound("coin")
        status.add_coin(1)
        self.kill()


class Credit(Item):
    """
    落ちている単位に関するクラス
    """
    def __init__(self, center: tuple[int, int]):
        """
        引数 center：中心座標
        """
        super().__init__("credit", center)

    def taken(self, player: Player, status: Status):
        """
        単位を1つ増やす
        引数1 player：主人公
        引数2 status：残り時間，コイン，単位
        """
        play_sound("credit")
        status.credit += 1
        self.kill()


# ============================================================
# 担当：メンバーA　ぶつかるとミスになる敵
# ============================================================
def make_miss_enemies(stage: Stage) -> list[Enemy]:
    """
    ぶつかるとミスになる敵を，コースに並べる関数
    引数 stage：コース
    戻り値：敵のリスト
    """
    return []


# ============================================================
# 担当：メンバーB　じゃまをしてくる敵
# ============================================================
def make_trouble_enemies(stage: Stage) -> list[Enemy]:
    """
    じゃまをしてくる敵を，コースに並べる関数
    引数 stage：コース
    戻り値：敵のリスト
    """
    return []


# ============================================================
# 担当：メンバーC　アイテムと文字投げ
# ============================================================
def make_items(stage: Stage) -> list[Item]:
    """
    コインと単位以外のアイテムを，コースに並べる関数
    引数 stage：コース
    戻り値：アイテムのリスト
    """
    return []


# ============================================================
# 担当：守屋　ボスの教授
# ============================================================
def boss_battle(screen: pg.Surface):
    """
    教授室でのボス戦を行う関数（今は準備中の画面だけを出す）
    引数 screen：画面Surface
    """
    show_message(screen, "教授室に着いた！", "ボス戦は準備中です")


# ============================================================
# 担当：メンバーD　進行と演出（中間ポイント，再履修と退学，退学馬，結末）
# ============================================================
def quit_game():
    """
    ウィンドウを閉じて，プログラムを終了する関数
    """
    pg.quit()
    sys.exit()


def wait_space(screen: pg.Surface):
    """
    Spaceキーが押されるまで，今の画面のまま待つ関数
    引数 screen：画面Surface
    """
    clock = pg.time.Clock()
    pg.event.clear(pg.KEYDOWN)  # 前の場面で押されたキーは無視する
    while True:
        for event in pg.event.get():
            if event.type == pg.QUIT:
                quit_game()
            if event.type == pg.KEYDOWN and event.key == pg.K_SPACE:
                return
        pg.display.update()
        clock.tick(FPS)


def title_screen(screen: pg.Surface):
    """
    タイトル画面を表示する関数
    引数 screen：画面Surface
    """
    screen.fill(BLUE)
    draw_text(screen, "限界4留伝説", 96, (WIDTH//2, 210), WHITE)
    draw_text(screen, "卒論提出まで、あと4分。", 36, (WIDTH//2, 310), WHITE)
    draw_text(screen, "Space：履修登録（はじめる）", 32, (WIDTH//2, 450), WHITE)
    draw_text(screen, "← →：移動　　Space：ジャンプ　　P：休学（一時停止）", 24, (WIDTH//2, 540), WHITE)
    wait_space(screen)


def show_message(screen: pg.Surface, title: str, text: str):
    """
    ゲームオーバーなどのメッセージを，画面いっぱいに表示する関数
    引数1 screen：画面Surface
    引数2 title：大きく書く文字列
    引数3 text：その下に書く文字列
    """
    screen.fill(BLACK)
    draw_text(screen, title, 72, (WIDTH//2, 240), WHITE)
    draw_text(screen, text, 32, (WIDTH//2, 350), WHITE)
    draw_text(screen, "Space：タイトルに戻る", 24, (WIDTH//2, 500), WHITE)
    wait_space(screen)


def play_course(screen: pg.Surface) -> str:
    """
    正門から教授室までのコースを遊ぶ関数
    引数 screen：画面Surface
    戻り値：終わり方（"goal"：教授室に着いた／"credit"：単位が0になった／"time"：時間切れ）
    """
    stage = Stage()
    status = Status()
    player = Player(stage.start_x, stage)
    enemies = pg.sprite.Group(make_enemies(stage))
    items = pg.sprite.Group(make_items(stage))
    items.add(Coin(place) for place in stage.coin_places)
    items.add(Credit(place) for place in stage.credit_places)
    respawn_x = stage.start_x  # ミスしたときに再開する場所
    paused = False  # 一時停止中か

    clock = pg.time.Clock()
    while True:
        dt = clock.tick(FPS)/1000  # 前のフレームからの経過時間（秒）
        for event in pg.event.get():
            if event.type == pg.QUIT:
                quit_game()
            if event.type == pg.KEYDOWN and event.key == pg.K_p:
                paused = not paused
            if event.type == pg.KEYDOWN and event.key == pg.K_SPACE and not paused:
                player.jump()

        if not paused:
            player.update(pg.key.get_pressed(), stage)
            if player.missed:
                if player.rect.top > HEIGHT+300:  # 落ちきったら，単位を1つ減らす
                    status.credit -= 1
                    if status.credit <= 0:
                        return "credit"
                    player = Player(respawn_x, stage)
                    stage.update(player)
                    enemies = pg.sprite.Group(make_enemies(stage))
            else:
                stage.update(player)
                if player.rect.centerx >= stage.check_x:  # 中間地点を通ったら，次からここで再開する
                    respawn_x = stage.check_x
                enemies.update(stage, player)
                for enemy in pg.sprite.spritecollide(player, enemies, False):
                    if player.missed:  # 同時に2体に当たっても，ミスは1回
                        break
                    if enemy.can_stomp and player.is_stomping(enemy):
                        enemy.stomped(player, status)
                        player.vy = -player.bounce_power
                    else:
                        enemy.touched(player, status)
                for item in pg.sprite.spritecollide(player, items, False):
                    item.taken(player, status)
                status.remain -= dt
                if status.remain <= 0:
                    return "time"
                if player.rect.centerx >= stage.goal_x and not player.missed:
                    return "goal"

        stage.draw(screen)
        for item in items:
            item.draw(screen, stage.scroll)
        for enemy in enemies:
            enemy.draw(screen, stage.scroll)
        player.draw(screen, stage.scroll)
        status.draw(screen)
        if paused:
            draw_text(screen, "休学", 96, (WIDTH//2, 260), BLUE)
            draw_text(screen, "P：復学", 32, (WIDTH//2, 350), BLUE)
        pg.display.update()


# ============================================================
# 全体の流れ
# ============================================================
def make_enemies(stage: Stage) -> list[Enemy]:
    """
    コースに出てくる敵をすべて作る関数
    引数 stage：コース
    戻り値：敵のリスト
    """
    samples = [Enemy("enemy_sample", x, stage) for x in stage.enemy_places]  # 見本の敵
    return samples + make_miss_enemies(stage) + make_trouble_enemies(stage)


def main():
    """
    タイトル，コース，ボス戦を順番に表示する関数
    """
    pg.display.set_caption("限界4留伝説")
    screen = pg.display.set_mode((WIDTH, HEIGHT))
    while True:
        title_screen(screen)
        result = play_course(screen)
        if result == "goal":
            boss_battle(screen)
        elif result == "time":
            show_message(screen, "17:00になりました", "卒論は受け付けてもらえなかった")
        else:
            show_message(screen, "単位が0になりました", "もう後がない")


if __name__ == "__main__":
    pg.init()
    main()
