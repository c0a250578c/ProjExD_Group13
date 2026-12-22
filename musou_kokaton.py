import math
import os
import random
import sys
import time
import pygame as pg


WIDTH = 1100  # ゲームウィンドウの幅
HEIGHT = 650  # ゲームウィンドウの高さ
os.chdir(os.path.dirname(os.path.abspath(__file__)))


def check_bound(obj_rct: pg.Rect) -> tuple[bool, bool]:
    """
    オブジェクトが画面内or画面外を判定し，真理値タプルを返す関数
    引数：こうかとんや爆弾，ビームなどのRect
    戻り値：横方向，縦方向のはみ出し判定結果（画面内：True／画面外：False）
    """
    yoko, tate = True, True
    if obj_rct.left < 0 or WIDTH < obj_rct.right:
        yoko = False
    if obj_rct.top < 0 or HEIGHT < obj_rct.bottom:
        tate = False
    return yoko, tate


def calc_orientation(org: pg.Rect, dst: pg.Rect) -> tuple[float, float]:
    """
    orgから見て，dstがどこにあるかを計算し，方向ベクトルをタプルで返す
    引数1 org：爆弾SurfaceのRect
    引数2 dst：こうかとんSurfaceのRect
    戻り値：orgから見たdstの方向ベクトルを表すタプル
    """
    x_diff, y_diff = dst.centerx-org.centerx, dst.centery-org.centery
    norm = math.sqrt(x_diff**2+y_diff**2)
    return x_diff/norm, y_diff/norm


class Bird(pg.sprite.Sprite):
    """
    ゲームキャラクター（こうかとん）に関するクラス
    """
    delta = {  # 押下キーと移動量の辞書
        pg.K_UP: (0, -1),
        pg.K_DOWN: (0, +1),
        pg.K_LEFT: (-1, 0),
        pg.K_RIGHT: (+1, 0),
    }

    def __init__(self, num: int, xy: tuple[int, int]):
        """
        こうかとん画像Surfaceを生成する
        引数1 num：こうかとん画像ファイル名の番号
        引数2 xy：こうかとん画像の位置座標タプル
        """
        super().__init__()
        img0 = pg.transform.rotozoom(pg.image.load(f"fig/{num}.png"), 0, 0.9)
        img = pg.transform.flip(img0, True, False)  # デフォルトのこうかとん
        self.imgs = {
            (+1, 0): img,  # 右
            (+1, -1): pg.transform.rotozoom(img, 45, 0.9),  # 右上
            (0, -1): pg.transform.rotozoom(img, 90, 0.9),  # 上
            (-1, -1): pg.transform.rotozoom(img0, -45, 0.9),  # 左上
            (-1, 0): img0,  # 左
            (-1, +1): pg.transform.rotozoom(img0, 45, 0.9),  # 左下
            (0, +1): pg.transform.rotozoom(img, -90, 0.9),  # 下
            (+1, +1): pg.transform.rotozoom(img, -45, 0.9),  # 右下
        }
        self.dire = (+1, 0)
        self.image = self.imgs[self.dire]
        self.rect = self.image.get_rect()
        self.rect.center = xy
        self.speed = 10
        self.state = "normal"  # こうかとんの状態（"normal"：通常／"hyper"：無敵）
        self.hyper_life = 0  # 無敵状態の残り時間（フレーム数）

    def change_img(self, num: int, screen: pg.Surface):
        """
        こうかとん画像を切り替え，画面に転送する
        引数1 num：こうかとん画像ファイル名の番号
        引数2 screen：画面Surface
        """
        self.image = pg.transform.rotozoom(pg.image.load(f"fig/{num}.png"), 0, 0.9)
        screen.blit(self.image, self.rect)

    def update(self, key_lst: list[bool], screen: pg.Surface):
        """
        押下キーに応じてこうかとんを移動させる
        引数1 key_lst：押下キーの真理値リスト
        引数2 screen：画面Surface
        """
        sum_mv = [0, 0]
        for k, mv in __class__.delta.items():
            if key_lst[k]:
                sum_mv[0] += mv[0]
                sum_mv[1] += mv[1]
        self.rect.move_ip(self.speed*sum_mv[0], self.speed*sum_mv[1])
        if check_bound(self.rect) != (True, True):
            self.rect.move_ip(-self.speed*sum_mv[0], -self.speed*sum_mv[1])
        if not (sum_mv[0] == 0 and sum_mv[1] == 0):
            self.dire = tuple(sum_mv)
            self.image = self.imgs[self.dire]
        if self.state == "hyper":  # 無敵状態の間だけ，画像にラプラシアンフィルタを掛けて見た目を変える
            self.image = pg.transform.laplacian(self.imgs[self.dire])
            self.hyper_life -= 1  # 無敵状態の残り時間を1フレーム減らす
            if self.hyper_life < 0:  # 残り時間が尽きたら通常状態に戻す
                self.state = "normal"
                self.image = self.imgs[self.dire]
        screen.blit(self.image, self.rect)


class Bomb(pg.sprite.Sprite):
    """
    爆弾に関するクラス
    """
    colors = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0), (255, 0, 255), (0, 255, 255)]

    def __init__(self, emy: "Enemy", bird: Bird):
        """
        爆弾円Surfaceを生成する
        引数1 emy：爆弾を投下する敵機
        引数2 bird：攻撃対象のこうかとん
        """
        super().__init__()
        rad = random.randint(10, 50)  # 爆弾円の半径：10以上50以下の乱数
        self.image = pg.Surface((2*rad, 2*rad))
        color = random.choice(__class__.colors)  # 爆弾円の色：クラス変数からランダム選択
        pg.draw.circle(self.image, color, (rad, rad), rad)
        self.image.set_colorkey((0, 0, 0))
        self.rect = self.image.get_rect()
        # 爆弾を投下するemyから見た攻撃対象のbirdの方向を計算
        self.vx, self.vy = calc_orientation(emy.rect, bird.rect)
        self.rect.centerx = emy.rect.centerx
        self.rect.centery = emy.rect.centery+emy.rect.height//2
        self.speed = 6
        self.state = "active"  # 爆弾の状態、デフォルトはactive

    def update(self):
        """
        爆弾を速度ベクトルself.vx, self.vyに基づき移動させる
        引数 screen：画面Surface
        """
        self.rect.move_ip(self.speed*self.vx, self.speed*self.vy)
        if check_bound(self.rect) != (True, True):
            self.kill()


class Beam(pg.sprite.Sprite):
    """
    ビームに関するクラス
    """
    def __init__(
        self,
        bird: Bird,
        angle0: float = 0,
        scale: float = 1.0,
        speed: float = 10,
        bounces: int = 0,
    ):
        """
        ビーム画像Surfaceを生成する
        引数1 bird：ビームを放つこうかとん
        引数2 angle0：ビームの回転角度オフセット（度）
        引数3 scale：ビーム画像の拡大率
        引数4 speed：ビームの移動速度
        引数5 bounces：壁での最大反射回数
        """
        super().__init__()
        self.vx, self.vy = bird.dire
        angle = math.degrees(math.atan2(-self.vy, self.vx)) + angle0
        self.orig_img = pg.image.load(f"fig/beam.png")
        self.scale = scale
        self.image = pg.transform.rotozoom(self.orig_img, angle, self.scale)
        self.vx = math.cos(math.radians(angle))
        self.vy = -math.sin(math.radians(angle))
        self.rect = self.image.get_rect()
        self.rect.centery = bird.rect.centery+bird.rect.height*self.vy
        self.rect.centerx = bird.rect.centerx+bird.rect.width*self.vx
        self.speed = speed
        self.bounces = bounces

    def update(self):
        """
        ビームを速度ベクトルself.vx, self.vyに基づき移動させる
        壁反射回数が残っている場合は画面端で反射し，残っていない場合は画面外で削除する
        """
        self.rect.move_ip(self.speed*self.vx, self.speed*self.vy)
        if self.bounces > 0:
            reflected = False
            if self.rect.left < 0:
                self.rect.left = 0
                self.vx = abs(self.vx)
                reflected = True
            elif self.rect.right > WIDTH:
                self.rect.right = WIDTH
                self.vx = -abs(self.vx)
                reflected = True
            if self.rect.top < 0:
                self.rect.top = 0
                self.vy = abs(self.vy)
                reflected = True
            elif self.rect.bottom > HEIGHT:
                self.rect.bottom = HEIGHT
                self.vy = -abs(self.vy)
                reflected = True
            if reflected:
                self.bounces -= 1
                angle = math.degrees(math.atan2(-self.vy, self.vx))
                center = self.rect.center
                self.image = pg.transform.rotozoom(self.orig_img, angle, self.scale)
                self.rect = self.image.get_rect(center=center)
                self.rect.clamp_ip(pg.Rect(0, 0, WIDTH, HEIGHT))
        elif check_bound(self.rect) != (True, True):
            self.kill()


class NeoBeam:
    """
    弾幕（複数方向ビーム）に関するクラス
    """
    def __init__(
        self,
        bird: Bird,
        num: int,
        scale: float = 1.0,
        speed: float = 10,
        bounces: int = 0,
    ):
        """
        弾幕の生成設定を初期化する
        引数1 bird：ビームを放つこうかとん
        引数2 num：発射するビームの本数
        引数3 scale：ビーム画像の拡大率
        引数4 speed：ビームの移動速度
        引数5 bounces：壁での最大反射回数
        """
        self.bird = bird
        self.num = num
        self.scale = scale
        self.speed = speed
        self.bounces = bounces

    def gen_beams(self) -> list[Beam]:
        """
        -50°〜+50°の範囲で指定本数のBeamインスタンスを生成し，リストで返す
        戻り値：Beamインスタンスのリスト
        """
        if self.num <= 1:
            angles = [0.0]
        else:
            step = 100 / (self.num - 1)
            angles = [-50 + step * i for i in range(self.num)]
        return [
            Beam(self.bird, angle, self.scale, self.speed, self.bounces)
            for angle in angles
        ]


class ChargeShot:
    """
    スペースキー長押しによるチャージショット（弾幕）を管理・描画するクラス
    """
    MAX_CHARGE_FRAMES = 420  # 最大チャージフレーム数（50FPSで約8.4秒）
    ACCEL_RATIO = 9.0  # 最終チャージ速度が初期速度の何倍になるか（指数加速）
    # (必要チャージ進捗%, ビーム本数, 拡大率, 速度, 壁反射回数, ゲージ色)
    LEVELS = [
        (0.0, 1, 1.0, 10, 0, (220, 220, 220)),        # 短押し：通常ビーム
        (100.0 / 3, 3, 1.3, 13, 1, (0, 200, 255)),    # Lv.1（約5.0秒）：3方向・1回反射
        (200.0 / 3, 5, 1.6, 16, 2, (255, 200, 0)),    # Lv.2（約7.1秒）：5方向・2回反射
        (100.0, 7, 2.0, 20, 3, (255, 60, 60)),        # MAX（8.4秒）：7方向・3回反射
    ]

    def __init__(self):
        self.charging = False
        self.charge_frames = 0
        self.charge = 0.0
        self.bar_width = 70
        self.bar_height = 8

    def start(self):
        """チャージを開始する"""
        self.charging = True
        self.charge_frames = 0
        self.charge = 0.0

    def _get_level_info(self) -> tuple[float, int, float, float, int, tuple[int, int, int]]:
        """現在のチャージ量に対応する段階設定を返す"""
        current = __class__.LEVELS[0]
        for level in __class__.LEVELS:
            if self.charge >= level[0]:
                current = level
        return current

    def release(self, bird: Bird) -> list[Beam]:
        """
        チャージを解放し，チャージ量に応じたビームのリストを返す
        引数 bird：ビームを放つこうかとん
        戻り値：生成されたBeamインスタンスのリスト
        """
        if not self.charging:
            return []
        _, num, scale, speed, bounces, _ = self._get_level_info()
        self.charging = False
        self.charge_frames = 0
        self.charge = 0.0
        if num == 1:
            return [Beam(bird)]
        return NeoBeam(bird, num, scale, speed, bounces).gen_beams()

    def update(
        self,
        bird: Bird,
        beams: pg.sprite.Group,
        screen: pg.Surface,
        tmr: int,
    ):
        """
        チャージ量を加速度的に更新し，チャージ中であればこうかとんの近くにゲージを描画する
        """
        if not self.charging:
            return
        if not pg.key.get_pressed()[pg.K_SPACE]:
            beams.add(self.release(bird))
            return
        self.charge_frames = min(self.charge_frames + 1, __class__.MAX_CHARGE_FRAMES)
        if self.charge_frames >= __class__.MAX_CHARGE_FRAMES:
            self.charge = 100.0
        else:
            ratio = self.charge_frames / __class__.MAX_CHARGE_FRAMES
            self.charge = 100.0 * (__class__.ACCEL_RATIO**ratio - 1.0) / (__class__.ACCEL_RATIO - 1.0)
        if self.charge_frames < 5:
            return

        bar_x = bird.rect.centerx - self.bar_width // 2
        bar_y = bird.rect.bottom + 8
        if bar_y + self.bar_height > HEIGHT:
            bar_y = bird.rect.top - self.bar_height - 8
        bar_x = max(2, min(WIDTH - self.bar_width - 2, bar_x))

        bg_rect = pg.Rect(bar_x, bar_y, self.bar_width, self.bar_height)
        pg.draw.rect(screen, (40, 40, 40), bg_rect)
        fill_w = int(self.bar_width * (self.charge / 100.0))
        _, _, _, _, _, color = self._get_level_info()
        if self.charge >= 100.0 and (tmr // 4) % 2 == 0:
            color = (255, 255, 120)
        if fill_w > 0:
            pg.draw.rect(screen, color, pg.Rect(bar_x, bar_y, fill_w, self.bar_height))

        for threshold, *_ in __class__.LEVELS[1:-1]:
            sep_x = bar_x + int(self.bar_width * (threshold / 100.0))
            pg.draw.line(screen, (255, 255, 255), (sep_x, bar_y), (sep_x, bar_y + self.bar_height - 1), 1)
        pg.draw.rect(screen, (255, 255, 255), bg_rect, 1)


class Explosion(pg.sprite.Sprite):
    """
    爆発に関するクラス
    """
    def __init__(self, obj: "Bomb|Enemy", life: int):
        """
        爆弾が爆発するエフェクトを生成する
        引数1 obj：爆発するBombまたは敵機インスタンス
        引数2 life：爆発時間
        """
        super().__init__()
        img = pg.image.load(f"fig/explosion.gif")
        self.imgs = [img, pg.transform.flip(img, 1, 1)]
        self.image = self.imgs[0]
        self.rect = self.image.get_rect(center=obj.rect.center)
        self.life = life

    def update(self):
        """
        爆発時間を1減算した爆発経過時間_lifeに応じて爆発画像を切り替えることで
        爆発エフェクトを表現する
        """
        self.life -= 1
        self.image = self.imgs[self.life//10%2]
        if self.life < 0:
            self.kill()


class Enemy(pg.sprite.Sprite):
    """
    敵機に関するクラス
    """
    imgs = [pg.image.load(f"fig/alien{i}.png") for i in range(1, 4)]

    def __init__(self):
        super().__init__()
        self.image = pg.transform.rotozoom(random.choice(__class__.imgs), 0, 0.8)
        self.rect = self.image.get_rect()
        self.rect.center = random.randint(0, WIDTH), 0
        self.vx, self.vy = 0, +6
        self.bound = random.randint(50, HEIGHT//2)  # 停止位置
        self.state = "down"  # 降下状態or停止状態
        self.interval = random.randint(50, 300)  # 爆弾投下インターバル

    def update(self):
        """
        敵機を速度ベクトルself.vyに基づき移動（降下）させる
        ランダムに決めた停止位置_boundまで降下したら，_stateを停止状態に変更する
        引数 screen：画面Surface
        """
        if self.rect.centery > self.bound:
            self.vy = 0
            self.state = "stop"
        self.rect.move_ip(self.vx, self.vy)


class Score:
    """
    打ち落とした爆弾，敵機の数をスコアとして表示するクラス
    爆弾：1点
    敵機：10点
    """
    def __init__(self):
        self.font = pg.font.Font(None, 50)
        self.color = (0, 0, 255)
        self.value = 0
        self.image = self.font.render(f"Score: {self.value}", 0, self.color)
        self.rect = self.image.get_rect()
        self.rect.center = 100, HEIGHT-50

    def update(self, screen: pg.Surface):
        self.image = self.font.render(f"Score: {self.value}", 0, self.color)
        screen.blit(self.image, self.rect)

class EMP:
    """
    発動時に存在する敵機と爆弾を無効化するクラス
    """
    def __init__(self, emys: pg.sprite.Group, bombs: pg.sprite.Group, screen: pg.Surface):
        """
        敵機と爆弾を無効化し，画面全体に半透明の黄色矩形を0.05秒表示する
        """
        # 敵機の無効化
        for emy in emys:
            emy.interval = math.inf  # intervalを無限大(inf)に設定
            emy.image = pg.transform.laplacian(emy.image)

        # 爆弾の無効化
        for bomb in bombs:
            bomb.speed /= 2
            bomb.state = "inactive"  # 爆弾のステータスをinactiveに変更する

        image = pg.Surface((WIDTH, HEIGHT))  # 新たなSurfaceを作る
        pg.draw.rect(image, (255, 255, 0), (0, 0, WIDTH, HEIGHT))  # 黄色の短形
        image.set_alpha(128)
        screen.blit(image, (0,0))
        pg.display.update()
        time.sleep(0.05)  # 0.05秒描画



class Gravity(pg.sprite.Sprite):
    """
    画面全体を覆う重力場に関するクラス
    """
    def __init__(self, life: int):
        """
        画面全体を覆う半透明の黒い矩形Surfaceを生成する
        引数 life：発動時間（フレーム数）
        """
        super().__init__()
        self.image = pg.Surface((WIDTH, HEIGHT))
        pg.draw.rect(self.image, (0, 0, 0), (0, 0, WIDTH, HEIGHT))  # 黒い矩形
        self.image.set_alpha(128)  # 半透明にする
        self.rect = self.image.get_rect()
        self.life = life

    def update(self):
        """
        発動時間を1減らし，0未満になったらグループから削除する
        """
        self.life -= 1
        if self.life < 0:
            self.kill()


class Life:
    """
    残機数（ライフ）をハートで画面右下に表示するクラス
    """
    def __init__(self, num: int):
        """
        ハートのSurfaceを生成する
        引数 num：初期残機数
        """
        self.num = num
        self.image = pg.Surface((40, 40))  # 40x40の空のSurface
        points = [(16*math.sin(t/100)**3 + 20,
                   -(13*math.cos(t/100) - 5*math.cos(2*t/100)
                     - 2*math.cos(3*t/100) - math.cos(4*t/100)) + 20
                   ) for t in range(0, 628)]
        pg.draw.polygon(self.image, (255, 0, 0), points)  # 赤いハートを描く
        self.image.set_colorkey((0, 0, 0))  # 黒い部分を透明にする
        self.rect = self.image.get_rect()

    def update(self, screen: pg.Surface):
        """
        残機数の数だけハートを右から順に描画する
        引数 screen：画面Surface
        """
        for i in range(self.num):
            self.rect.center = WIDTH-50-50*i, HEIGHT-50  # 一番右が右から50・下から50
            screen.blit(self.image, self.rect)



class Shield(pg.sprite.Sprite):
    """
    防御壁に関するクラス
    """
    def __init__(self, bird: Bird, life: int):
        """
        こうかとんの向いている方向に光る防御壁を生成する
        引数1 bird：防御壁を出すこうかとん
        引数2 life：発動時間
        """
        super().__init__()
        width, height = 20, bird.rect.height*2
        vx, vy = bird.dire
        angle = math.degrees(math.atan2(-vy, vx))
        self.imgs = []
        for glow in [(0, 100, 255), (0, 220, 255)]:  # 光の色を2種類用意
            img = pg.Surface((width, height), pg.SRCALPHA)  # 透明なSurface
            pg.draw.rect(img, (0, 0, 255, 150), (0, 0, width, height), border_radius=10)  # 外側の青
            pg.draw.rect(img, (*glow, 220), (3, 3, width-6, height-6), border_radius=7)  # 内側の光
            pg.draw.rect(img, (255, 255, 255), (7, 7, width-14, height-14), border_radius=3)  # 白い芯
            self.imgs.append(pg.transform.rotate(img, angle))
        self.blank = pg.Surface(self.imgs[0].get_size(), pg.SRCALPHA)  # 点滅の消灯用
        self.image = self.imgs[0]
        self.rect = self.image.get_rect()
        # こうかとんの中心から，向いている方向に1体分ずらす
        self.rect.centerx = bird.rect.centerx+bird.rect.width*math.cos(math.radians(angle))
        self.rect.centery = bird.rect.centery-bird.rect.height*math.sin(math.radians(angle))
        self.life = life

    def update(self):
        """
        発動時間を1減算し，光らせる（残り100フレーム未満は点滅）
        0未満になったら防御壁を削除する
        """
        self.life -= 1
        self.image = self.imgs[self.life//8 % 2]  # 8フレームごとに色を切り替える
        if self.life < 100 and self.life//5 % 2 == 0:  # 消える直前の点滅
            self.image = self.blank
        if self.life < 0:
            self.kill()


def main():
    pg.display.set_caption("真！こうかとん無双")
    screen = pg.display.set_mode((WIDTH, HEIGHT))
    bg_img = pg.image.load(f"fig/pg_bg.jpg")
    score = Score()
    life = Life(3)

    bird = Bird(3, (900, 400))
    bombs = pg.sprite.Group()
    beams = pg.sprite.Group()
    exps = pg.sprite.Group()
    emys = pg.sprite.Group()
    shields = pg.sprite.Group()
    gras = pg.sprite.Group()
    charge_shot = ChargeShot()

    tmr = 0
    clock = pg.time.Clock()
    while True:
        key_lst = pg.key.get_pressed()
        for event in pg.event.get():
            if event.type == pg.QUIT:
                return 0
            if event.type == pg.KEYDOWN and event.key == pg.K_SPACE:
                charge_shot.start()
            if event.type == pg.KEYUP and event.key == pg.K_SPACE:
                beams.add(charge_shot.release(bird))
            if event.type == pg.KEYDOWN and event.key == pg.K_s:
                if score.value > 50 and len(shields) == 0:
                    shields.add(Shield(bird, 400))
                    score.value -= 50
            if event.type == pg.KEYDOWN and event.key == pg.K_RETURN and score.value > 200:
                gras.add(Gravity(400))  # 400フレームの重力場を発動
                score.value -= 200  # スコアを200消費
            if event.type == pg.KEYDOWN and event.key == pg.K_e and score.value > 20:  # もしeキーが押され、スコアが20より大きかった場合
                score.value -= 20  # スコアから20差し引き
                EMP(emys, bombs, screen)  # EMP発動!!!!
            if event.type == pg.KEYDOWN and event.key == pg.K_RSHIFT and score.value > 100:
                # 右Shiftキー押下，かつ，スコアが100より大きいとき，スコアを100消費して無敵状態にする
                bird.state = "hyper"
                bird.hyper_life = 500
                score.value -= 100
        screen.blit(bg_img, [0, 0])

        if tmr%200 == 0:  # 200フレームに1回，敵機を出現させる
            emys.add(Enemy())

        for emy in emys:
            if emy.state == "stop" and tmr%emy.interval == 0:
                # 敵機が停止状態に入ったら，intervalに応じて爆弾投下
                bombs.add(Bomb(emy, bird))

        for emy in pg.sprite.groupcollide(emys, beams, True, True).keys():  # ビームと衝突した敵機リスト
            exps.add(Explosion(emy, 100))  # 爆発エフェクト
            score.value += 10  # 10点アップ
            bird.change_img(6, screen)  # こうかとん喜びエフェクト

        for bomb in pg.sprite.groupcollide(bombs, beams, True, True).keys():  # ビームと衝突した爆弾リスト
            exps.add(Explosion(bomb, 50))  # 爆発エフェクト
            score.value += 1  # 1点アップ

        for bomb in pg.sprite.groupcollide(bombs, shields, True, False).keys():  # 防御壁と衝突した爆弾リスト
            exps.add(Explosion(bomb, 50))  # 爆発エフェクト
        shields.update()
        shields.draw(screen)
        
        for bomb in pg.sprite.groupcollide(bombs, gras, True, False).keys():  # 重力場内の爆弾
            exps.add(Explosion(bomb, 50))  # 爆発エフェクト

        for emy in pg.sprite.groupcollide(emys, gras, True, False).keys():  # 重力場内の敵機
            exps.add(Explosion(emy, 100))  # 爆発エフェクト

        for bomb in pg.sprite.spritecollide(bird, bombs, True):  # こうかとんと衝突した爆弾リスト
            if bomb.state == "inactive":  # もし爆弾の状態がinactiveなら当たってもゲームオーバーとならない
                continue
            if bird.state == "hyper":  # 無敵状態なら，ゲームオーバーにせず爆弾を爆発させて1点アップ
                exps.add(Explosion(bomb, 50))
                score.value += 1
                continue
            life.num -= 1  # 残機を1減らす
            if life.num <= 0:  # 残機が0になったらゲームオーバー
                bird.change_img(8, screen)  # こうかとん悲しみエフェクト
                score.update(screen)
                pg.display.update()
                time.sleep(2)
                return

        bird.update(key_lst, screen)
        charge_shot.update(bird, beams, screen, tmr)
        beams.update()
        beams.draw(screen)
        emys.update()
        emys.draw(screen)
        bombs.update()
        bombs.draw(screen)
        gras.update()
        gras.draw(screen)
        exps.update()
        exps.draw(screen)
        score.update(screen)
        life.update(screen)
        pg.display.update()
        tmr += 1
        clock.tick(50)


if __name__ == "__main__":
    pg.init()
    main()
    pg.quit()
    sys.exit()