use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);

my ($root,@waves)=@ARGV;
die "expected path and waves" unless @waves;
my %totals;
for my $w (@waves) {
    die $w unless $w=~/^(original|ninth|tenth|eleventh|twelfth|thirteenth|fourteenth)$/;
    my $original=$w eq 'original';
    my $dir=$original?'whole/results/full-roots':"whole/results/$w";
    my $cases=index_by("$dir/".($original?'cases':'all-audit').'.csv','issue');
    my $rank=index_by("$root/$w-null.csv",'issue');
    my (%targets,%proposed);
    for my $r (rows("$dir/".($original?'targets.csv':'targets.tsv.gz'))) {
        next if $original && (!$r->{off_root} || $r->{matches}!=1);
        push @{$targets{$r->{issue}}},$r->{method};
    }
    for my $r (rows("$root/$w-null.tsv")) {
        my $q=$r->{issue};
        die "unknown $q" unless $cases->{$q};
        my $key=join('/',@$r{qw(file producer declaration)});
        die "duplicate $q" if $proposed{$q}{$key};
        $proposed{$q}{$key}=$r;
    }
    for my $q (sort keys %$cases) {
        my $c=$cases->{$q};
        my $a=delete $rank->{$q} or die $q;
        my @p=values %{$proposed{$q}//{}};
        my @flag=grep { $_->{kind} ne 'other' } @p;
        die "counts $q" unless @flag==$a->{nullable} && @p==$a->{producers} && $a->{repo} eq $c->{repo};
        my @sets=("$w/all");
        if ($original) {
            push @sets,"$w/hard" if $c->{strict};
            push @sets,"$w/no_method" if $c->{trace_strict};
        } elsif ($c->{primary}) {
            push @sets,"$w/hard";
            push @sets,'historical/hard' if $w ne 'fourteenth';
        }
        my $before=$original?($c->{receiver_targets}?$c->{receiver_through}:0):$c->{initialized};
        my $prior=$before>0 && $before<=10;
        my $match=0;
        for my $p (@flag) {
            my @hit=grep {
                /^\Q$p->{file}\E:(\d+)-(\d+) \Q$p->{producer}\E$/ &&
                    $1<=$p->{declaration} && $p->{declaration}<=$2
            } @{$targets{$q}//[]};
            $match++ if @hit==1;
        }
        for my $set (@sets) {
            my $t=($totals{$set}//={});
            $t->{reports}++;
            $t->{traces}+= $a->{traces}>0;
            $t->{files}+= $a->{files}>0;
            $t->{producer}+= @p>0;
            $t->{nullable}+= @flag>0;
            $t->{matching}+= $match>0;
            $t->{before}+= $prior;
            $t->{lower}+= $match ? @flag<=10 : $prior && $before+@flag<=10;
            $t->{upper}+= $match ? @flag<=10 : $prior;
        }
    }
    die "extra $w" if keys %$rank;
}
my @columns=qw(reports traces files producer nullable matching before lower upper);
print join(',','scope',@columns),"\n";
for my $s (sort keys %totals) {
    print join(',',$s,@{$totals{$s}}{@columns}),"\n";
}
