package LogEvidence;
use strict;
use warnings;
use Exporter 'import';
use Time::Local qw(timegm_modern);
our @EXPORT_OK=qw(evidence opaque);
sub instant {
    my ($s)=@_;
    my @t=substr($s,0,180)=~/(?<!\d)(\d{4}-\d\d-\d\d[T ]\d\d:\d\d:\d\d(?:[.,]\d{1,9})?(?:Z|[+-]\d\d:?\d\d)?)(?![\d.,+-])/g;
    return unless @t==1;
    my ($y,$mo,$d,$h,$m,$sec,$ms,$z,$sign,$hh,$mm)=$t[0]=~/^(\d{4})-(\d\d)-(\d\d)[T ](\d\d):(\d\d):(\d\d)(?:[.,](\d+))?(Z|([+-])(\d\d):?(\d\d))?$/;
    return if !defined $sec || $sec>59 || (defined $sign && ($hh>14 || $mm>59 || ($hh==14 && $mm!=0)));
    my $epoch=eval { timegm_modern($sec,$m,$h,$d,$mo-1,$y) };
    return if $@;
    return '' unless defined $z;
    return '' if $z =~ /^-00:?00$/;
    $epoch-=($sign eq '+'?1:-1)*($hh*3600+$mm*60) if defined $sign;
    return $epoch.'.'.substr(($ms//'').'000000000',0,9);
}
sub opaque {
    my (%seen,%distinct,%tokens,%braces,%clock,%dated,%same);
    my ($present,$ambiguous,$usable)=(0,0,0);
    my $uuid=qr/(?<![a-zA-Z0-9])([0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12})(?![a-zA-Z0-9])/i;
    my @months=qw(jan feb mar apr may jun jul aug sep oct nov dec);
    my %month=map { $months[$_]=>$_+1 } 0..11;
    for my $line (@_) {
        next if $seen{$line}++;
        my %ids;
        while ($line=~/$uuid/g) {
            my $v=lc $1;
            next if $v=~/^[0-]+$/ || $v=~/^[f-]+$/;
            $ids{$v}=1;
        }
        my @v=keys %ids;
        next unless @v;
        ++$present;
        $distinct{$_}=1 for @v;
        if (@v>1) { ++$ambiguous; next }
        my $id=$v[0];
        ++$tokens{$id};
        ++$usable;
        ++$braces{$id} if substr($line,0,180)=~/\[\Q$id\E\]/i;
        my $head=substr($line,0,180);
        $head=~s{\b(\d\d?) (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) (\d{4})\b}{sprintf("%04d-%02d-%02d",$3,$month{lc $2},$1)}ige;
        my $time=instant($head);
        next unless defined $time;
        ++$dated{$id};
        next unless length $time;
        ++$clock{$id}{$time};
        ++$same{$id} if $clock{$id}{$time}>1;
    }
    return ($present,$ambiguous,$usable,scalar(keys %distinct),scalar(grep { $_>1 } values %tokens),
        scalar(grep { $_>1 } values %braces),scalar(grep { $_>1 } values %dated),
        scalar(grep { keys(%$_)>1 } values %clock),scalar(keys %same));
}
sub evidence {
    my (%distinct,%ids,%thread,%clock,%level,%bracket);
    my $named=0;
    my ($date,$zone)=(0,0);
    for my $line (@_) {
        next if $distinct{$line}++;
        my $time=instant($line);
        $date++ if defined $time;
        $zone++ if length($time//'');
        $level{$1}=1 if substr($line,0,180)=~/\b(TRACE|DEBUG|INFO|WARN(?:ING)?|ERROR|FATAL)\b/;
        my %seen;
        my $prefix=substr($line,0,180);
        $named++ if $line=~/(?:trace|request|correlation|invocation|span|thread)[_ -]?id|traceparent/i;
        my %tags;
        while ($prefix=~/\[([^\[\]]{1,100})\]/g) {
            my $tag=$1;
            next unless $tag=~/^(?:main|Thread-\d+|pool-\d+-thread-\d+|[^\s]*-(?:exec|handler|worker|thread)-?\d+)$/i;
            $tags{$tag}=1;
        }
        $bracket{$_}++ for keys %tags;
        while ($line=~/(?<![\w.-])(trace[_-]?id|span[_-]?id|request[_-]?id|invocation[_-]?id|correlation[_-]?id|traceparent|thread(?:[_-]?id)?)["']?\s*[:=]\s*["']?([a-z0-9][a-z0-9_.:-]{4,})(?=[\s"',;\]\)}]|$)/ig) {
            my ($k,$v)=(lc($1),$2);
            $k=~s/[_-]//g;
            next if $v=~/^(?:unknown|undefined|false|default|empty|missing|0+|none|null|unset|redacted|[x*]+)$/i;
            if ($k eq 'traceparent') {
                next unless $v=~/^00-([a-f0-9]{32})-[a-f0-9]{16}-[a-f0-9]{2}$/i;
                $v=$1;
                next if $v=~/^0+$/;
            }
            $seen{$k}{$v}=1;
        }
        for my $k (keys %seen) {
            my @v=keys %{$seen{$k}};
            next unless @v==1;
            my $key="$k=$v[0]";
            if ($k=~/^thread/) { $thread{$key}++; next }
            $ids{$key}++;
            $clock{$key}{$time}=1 if length($time//'');
        }
    }
    return (scalar(@_),scalar(keys %distinct),scalar(keys %level),$date,$zone,scalar(grep {$_>1} values %thread),scalar(grep {$_>1} values %ids),scalar(grep {keys(%$_)>1} values %clock),$named,scalar(grep {$_>1} values %bracket));
}
1;
