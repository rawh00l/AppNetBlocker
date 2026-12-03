package com.rawh00l.appnetblocker.ui.components

import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.rawh00l.appnetblocker.ui.theme.LocalNetBlockerColors

@Composable
fun IosPillSwitch(
    checked: Boolean,
    onCheckedChange: (Boolean) -> Unit,
    modifier: Modifier = Modifier,
) {
    val colors = LocalNetBlockerColors.current
    val thumbProgress by animateFloatAsState(
        targetValue = if (checked) 1f else 0f,
        animationSpec = tween(durationMillis = 190, easing = FastOutSlowInEasing),
        label = "thumbProgress",
    )
    val trackColor by animateColorAsState(
        targetValue = if (checked) colors.green else colors.switchOff,
        animationSpec = tween(durationMillis = 190),
        label = "trackColor",
    )

    val interactionSource = remember { MutableInteractionSource() }

    Canvas(
        modifier = modifier
            .size(width = 48.dp, height = 28.dp)
            .clip(RoundedCornerShape(14.dp))
            .clickable(
                interactionSource = interactionSource,
                indication = null,
            ) { onCheckedChange(!checked) }
    ) {
        val w = size.width
        val h = size.height
        val margin = 2.5.dp.toPx()
        val knobSize = h - margin * 2f

        drawRoundRect(
            color = trackColor,
            topLeft = Offset.Zero,
            size = Size(w, h),
            cornerRadius = CornerRadius(h / 2f, h / 2f),
        )

        val travel = w - margin * 2f - knobSize
        val knobX = margin + thumbProgress * travel
        val knobRadius = knobSize / 2f

        drawCircle(
            color = Color.Black.copy(alpha = 0.16f),
            radius = knobRadius,
            center = Offset(knobX + knobRadius, margin + knobRadius + 1.dp.toPx()),
        )
        drawCircle(
            color = Color.White,
            radius = knobRadius,
            center = Offset(knobX + knobRadius, margin + knobRadius),
        )
    }
}

@Composable
fun StatusPillBadge(isBlocked: Boolean) {
    val colors = LocalNetBlockerColors.current
    val fg = if (isBlocked) colors.red else colors.green
    val bg = fg.copy(alpha = 0.13f)
    val border = fg.copy(alpha = 0.30f)

    Box(
        modifier = Modifier
            .height(22.dp)
            .clip(RoundedCornerShape(11.dp))
            .background(bg)
            .border(1.dp, border, RoundedCornerShape(11.dp))
            .padding(horizontal = 8.dp),
        contentAlignment = Alignment.Center,
    ) {
        Text(
            text = if (isBlocked) "Blocked" else "Active",
            color = fg,
            fontSize = 10.5.sp,
            fontWeight = FontWeight.Bold,
        )
    }
}

enum class VectorIconKind { REFRESH, SETTINGS, BACK, SHIELD }

@Composable
fun VectorCircleButton(
    kind: VectorIconKind,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val colors = LocalNetBlockerColors.current
    Box(
        modifier = modifier
            .size(34.dp)
            .clip(CircleShape)
            .background(colors.bgSurface)
            .border(1.dp, colors.border, CircleShape)
            .clickable(onClick = onClick),
        contentAlignment = Alignment.Center,
    ) {
        Canvas(modifier = Modifier.size(16.dp)) {
            val w = size.width
            val h = size.height
            val cx = w / 2f
            val cy = h / 2f
            val stroke = Stroke(width = 1.7.dp.toPx(), cap = StrokeCap.Round, join = StrokeJoin.Round)
            val fg = colors.textPrimary

            when (kind) {
                VectorIconKind.REFRESH -> {
                    drawArc(
                        color = fg,
                        startAngle = -35f,
                        sweepAngle = 285f,
                        useCenter = false,
                        topLeft = Offset(2f, 2f),
                        size = Size(w - 4f, h - 4f),
                        style = stroke,
                    )
                    val path = Path().apply {
                        moveTo(w - 5f, 1.5f)
                        lineTo(w - 1.5f, 5.5f)
                        lineTo(w - 6f, 6f)
                    }
                    drawPath(path, color = fg, style = stroke)
                }
                VectorIconKind.SETTINGS -> {
                    listOf(-4.2.dp.toPx(), 0f, 4.2.dp.toPx()).forEachIndexed { idx, oy ->
                        val y = cy + oy
                        drawLine(fg, Offset(2f, y), Offset(w - 2f, y), strokeWidth = 1.6.dp.toPx(), cap = StrokeCap.Round)
                        val kx = if (idx == 1) cx - 2.6.dp.toPx() else cx + 2.6.dp.toPx()
                        drawCircle(colors.bgSurface, radius = 2.1.dp.toPx(), center = Offset(kx, y))
                        drawCircle(fg, radius = 2.1.dp.toPx(), center = Offset(kx, y), style = Stroke(1.5.dp.toPx()))
                    }
                }
                VectorIconKind.BACK -> {
                    val path = Path().apply {
                        moveTo(cx + 2.5.dp.toPx(), cy - 5.dp.toPx())
                        lineTo(cx - 2.5.dp.toPx(), cy)
                        lineTo(cx + 2.5.dp.toPx(), cy + 5.dp.toPx())
                    }
                    drawPath(path, color = fg, style = stroke)
                }
                VectorIconKind.SHIELD -> {
                    val path = Path().apply {
                        moveTo(cx, 1.5f)
                        lineTo(w - 2f, 4f)
                        lineTo(w - 2.5f, h * 0.58f)
                        lineTo(cx, h - 1.5f)
                        lineTo(2.5f, h * 0.58f)
                        lineTo(2f, 4f)
                        close()
                    }
                    drawPath(path, color = fg, style = stroke)
                }
            }
        }
    }
}
