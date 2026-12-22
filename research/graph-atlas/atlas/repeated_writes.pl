use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use WriterLines qw(line_counts);
use Digest::SHA;
use Scalar::Util qw(looks_like_number);

my $d='whole/results/collection-origins';
my $index=index_by("$d/readers.csv",'issue');
my (%events,%targets,%seen);
for my $e (rows("$d/witnesses.csv")) {
    my $k=$e->{issue};
    die $k unless $index->{$k}{wave} eq $e->{wave};
    push @{$events{$k}},$e;
    die $k unless @{$events{$k}}==$e->{ordinal};
}
my @arms=qw(base same repeated different);
print "wave,issue,arm,pool,promoted,maximum,leaders,edits,first,top10,receipt\n";
sub assess {
    my ($k,$items,$digest)=@_;
    my $ref=$index->{$k};
    die "$k inventory" if $seen{$k}++ || @$items!=$ref->{pool} || $digest->hexdigest ne $ref->{candidate_order};
    my $counts=line_counts($events{$k}//[]);
    my (%id,%n);
    for my $item (@$items) {
        die "$k id" if $id{$item->[1]};
        $id{$item->[1]}=$item;
        ++$n{$item->[2]};
    }
    for my $e (@{$events{$k}//[]}) {
        die "$k endpoints" unless $id{$e->{reader}}[15]>0 && !$id{$e->{writer}}[15] && $id{$e->{writer}}[3];
    }
    for my $arm (@arms) {
        my $basis=$counts->{$arm eq 'repeated'?'same':$arm}//{};
        my (@pool,$max,$active);
        $max=$active=0;
        my $receipt=Digest::SHA->new(256);
        for my $r (@$items) {
            my $v=$basis->{$r->[1]}//0;
            $v=0 if $arm eq 'repeated' && $v<2;
            $max=$v if $v>$max;
            ++$active if $v;
            my $score=length($r->[4])?$r->[4]:'0';
            die "$k score" unless looks_like_number($score) && $score>=0;
            push @pool,[$r->[1],$v,0+$score,$r->[2]];
            $receipt->add(join("\t",$r->[1],$v,$score)."\n");
        }
        my @leaders=sort {$a<=>$b} map {$_->[0]} grep {$max && $_->[1]==$max} @pool;
        my @gold=grep {$n{$_->[3]}==1 && $targets{$k}{$_->[3]}} @pool;
        die "$k mapping" unless @gold && @gold==keys %{$targets{$k}};
        my $best=(sort {$b->[1]<=>$a->[1] || $b->[2]<=>$a->[2]} @gold)[0];
        my $rank=grep {$_->[1]>$best->[1] || ($_->[1]==$best->[1] && $_->[2]>=$best->[2])} @pool;
        print join(',',$ref->{wave},$k,$arm,scalar(@pool),$active,$max,join(' ',@leaders),scalar(@gold),
            $rank,0+($rank<=10),$receipt->hexdigest),"\n";
    }
}
for my $w (qw(seventeenth eighteenth)) {
    my $dir="whole/results/$w";
    for my $r (rows("$dir/targets.tsv.gz")) {
        die 'duplicate target' if $targets{$r->{issue}}{$r->{method}}++;
    }
    open my $h,'-|','xz','-T1','-dc',"$dir/methods.tsv.xz" or die $!;
    my $header=<$h>;
    die 'schema' unless (split /\t/,$header)[15] eq 'all_role';
    my ($last,$sha,@items);
    while (<$h>) {
        my ($k)=split /\t/,$_,2;
        next unless $index->{$k};
        die $k if $index->{$k}{wave} ne $w;
        if (!defined($last) || $last ne $k) {
            assess($last,\@items,$sha) if defined $last;
            @items=();
            $sha=Digest::SHA->new(256);
            $last=$k;
        }
        my @r=split /\t/,$_,17;
        $sha->add(join("\t",@r[0..2])."\n");
        push @items,\@r;
    }
    close $h or die $?;
    assess($last,\@items,$sha) if defined $last;
}
die 'missing reader' unless keys(%seen)==keys(%$index);
