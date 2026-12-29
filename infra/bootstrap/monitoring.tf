# The app sends its own metrics, so this needs no agent in the cluster. The dashboard, the
# two alarms and the six metrics are all within CloudWatch's free tier.

locals {
  environments = ["production", "staging"]
  charts = [
    { title = "Requests per minute", metric = "Requests", stat = "Sum" },
    { title = "Server errors per minute", metric = "Errors", stat = "Sum" },
    { title = "Response time, slowest 5% (ms)", metric = "ResponseTime", stat = "p95" },
  ]
}

resource "aws_cloudwatch_metric_alarm" "app" {
  for_each = toset(local.environments)

  alarm_name          = "paper-edge-${each.key}"
  alarm_description   = "The app returned server errors, or stopped reporting. Expected while the cluster is off."
  namespace           = "PaperEdge"
  metric_name         = "Errors"
  dimensions          = { Environment = each.key }
  statistic           = "Sum"
  period              = 60
  comparison_operator = "GreaterThanOrEqualToThreshold"
  threshold           = 1
  evaluation_periods  = 3
  datapoints_to_alarm = 2
  treat_missing_data  = "breaching"
}

resource "aws_cloudwatch_dashboard" "app" {
  dashboard_name = "paper-edge"
  dashboard_body = jsonencode({
    start = "-PT1H"
    widgets = concat(
      [{
        type       = "alarm"
        width      = 24
        height     = 2
        properties = { title = "Is it healthy?", alarms = [for name in local.environments : aws_cloudwatch_metric_alarm.app[name].arn] }
      }],
      [for i, chart in local.charts : {
        type   = "metric"
        x      = i * 8
        y      = 2
        width  = 8
        height = 7
        properties = {
          title   = chart.title
          region  = "us-east-1"
          period  = 60
          stat    = chart.stat
          yAxis   = { left = { min = 0 } }
          metrics = [for name in local.environments : ["PaperEdge", chart.metric, "Environment", name, { label = name }]]
        }
      }],
    )
  })
}
