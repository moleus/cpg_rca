use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(min sum0);
use Digest::SHA qw(sha256_hex);

my @arms=qw(prior contract rotated priority specific shift damped dampedShift common commonShift);
my @bases=qw(registered distant);
my $src='whole/results/constraints42';

sub counts {
    my $levels=shift;
    my @hist=(0)x5;
    for my $l (@$levels) {
        die 'level' unless $l>=0 && $l<=4;
        $hist[$l]++;
    }
    $hist[$_]+=$hist[$_+1] for reverse 0..3;
    return \@hist;
}

sub cost {
    my ($base,$level,$counts,$power)=@_;
    my @score=map {my $v=$base->[$_]+5;
        ($power==1 ? $v : $v*$v)*$counts->[$level->[$_]]} 0..$#$base;
    return \@score;
}

sub worst {
    my ($v,$ids)=@_;
    return 0 unless @$ids;
    my $limit=min(@$v[@$ids]);
    return scalar grep {$_<=$limit} @$v;
}

sub common {
    my ($base,$level,$counts)=@_;
    my @factor=map {($counts->[$_>0 ? 1 : 0])*(16 >> $_)} 0..4;
    return [map {($base->[$_]+5)*$factor[$level->[$_]]} 0..$#$base];
}

sub evaluate {
    my ($wave,$out)=@_;
    my $before=index_by("$src/$wave-paired.csv",'issue');
    my %keys;
    for my $e (rows("$src/$wave-edits.csv")) {
        die 'duplicate' if $keys{$e->{issue}}{$e->{id}};
        $keys{$e->{issue}}{$e->{id}}=$e;
    }
    my $file="$src/$wave-active.xz";
    my $fh;
    if (-f $file) {
        open $fh,'-|','xz','-dc',$file or die $!;
        binmode $fh;
    }
    for my $p (rows("$src/$wave-receipts.csv")) {
        my $k=$p->{issue};
        my $r=delete $before->{$k};
        my $n=$p->{pool};
        die $k unless $r && $r->{rules} eq $p->{rules} && $n==$r->{candidates};
        my $e=delete($keys{$k})||{};
        die $k unless keys(%$e)==$r->{labels};
        my @idx=map {$_-1} keys %$e;
        my (%vec,$totals);
        if (length $r->{rules}) {
            die "$k missing vectors" unless $fh;
            for my $v (@bases,'signal','control') {
                my $byte=$v eq 'signal'||$v eq 'control';
                my $bytes=$byte ? $n : 4*$n;
                my $s;
                die "$k $v" unless read($fh,$s,$bytes)==$bytes && sha256_hex($s) eq $p->{$v};
                $vec{$v}=[unpack($byte ? 'C*' : 'V*',$s)];
            }
            $totals=counts($vec{signal});
            die "$k unequal" unless $totals->[1]==$r->{marked} &&
                "@$totals" eq join(' ',@{counts($vec{control})});
            for my $i (@idx) {
                my $ed=$e->{$i+1};
                die "$k $i" unless $i>=0 && $i<$n && $ed->{strength}==$vec{signal}[$i]
                    && $ed->{placebo}==$vec{control}[$i] && !grep {$ed->{$_}!=$vec{$_}[$i]} @bases;
            }
        }
        for my $b (@bases) {
            my @base=map {$_ eq 'prior' ? $r->{$b} : $r->{$b.'_'.$_}} @arms[0..3];
            my @values;
            if ($totals) {
                die "$k prior" unless worst($vec{$b},\@idx)==$base[0];
                for my $power (1,2) {
                    for my $m (qw(signal control)) {
                        push @values,worst(cost($vec{$b},$vec{$m},$totals,$power),\@idx);
                    }
                }
                for my $m (qw(signal control)) {
                    push @values,worst(common($vec{$b},$vec{$m},$totals),\@idx);
                }
            } else {
                die "$k inactive" if grep {$_!=$base[0]} @base;
                @values=($base[0])x6;
            }
            push @$out,[$wave,$k,@$r{qw(repo group separate rules candidates labels marked)},$b,@base,@values];
        }
    }
    die "$wave remaining" if %$before || %keys;
    if ($fh) {
        die "$file extra" unless read($fh,my $s,1)==0;
        close $fh or die "$file";
    }
}

sub audit {
    my @out;
    evaluate($_,\@out) for qw(ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth twentieth);
    die 'dimensions' unless @out==534 && sum0(map {$_->[6]} @out)==2*4716733 &&
        sum0(map {$_->[7]} @out)==2*1138 && 42==grep {length $_->[5]} @out;
    print join(',',qw(wave issue repo group separate rules pool labels marked base),@arms),"\n";
    print join(',',@$_),"\n" for @out;
}

audit() unless caller;
1;
