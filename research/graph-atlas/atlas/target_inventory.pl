use strict;
use warnings;
use FindBin;
use lib $FindBin::Bin;
use ApacheFields qw(production);

print "wave,group,reports,gold,kept,src_it,affected,only_src_it\n";
my %seen;
for my $wave (qw(ninth tenth eleventh twelfth)) {
    my $dir="whole/results/$wave";
    my (%cases,%total,%removed);
    open my $h,'<',"$dir/eligibility.csv" or die $!;
    chomp(my $head=<$h>);
    my @cols=split /,/,$head;
    while (<$h>) {
        chomp;
        my @v=split /,/,$_,-1;
        die "$wave eligibility" unless @v==@cols && !/"/;
        my %r;
        @r{@cols}=@v;
        my $k=$r{issue};
        die "duplicate $k" if $seen{$k}++;
        $cases{$k}=\%r;
    }
    open my $t,'-|','gzip','-dc',"$dir/targets.tsv.gz" or die $!;
    die "schema" unless <$t> eq "issue\tmethod\n";
    my %targets;
    while (<$t>) {
        chomp;
        my ($k,$name)=split /\t/;
        die "unknown $k" unless $cases{$k} && !$targets{$k}{$name}++;
        my ($file)=$name=~/^(.+\.java):\d+-\d+ /;
        die "$k $name" unless $file && production($file,$wave);
        ++$total{$k};
        ++$removed{$k} unless production($file,'future');
    }
    close $t or die $wave;
    my %groups;
    for my $k (sort keys %cases) {
        my $r=$cases{$k};
        my ($n,$m)=($total{$k}//0,$removed{$k}//0);
        die "$k count" unless $n==$r->{gold};
        for my $g ('intake',($r->{primary} ? 'primary' : ()),($m ? $k : ())) {
            my @add=(1,$n,$n-$m,$m,0+!!$m,0+!!($m && $m==$n));
            $groups{$g}[$_]+=$add[$_] for 0..$#add;
        }
    }
    print join(',',$wave,$_,@{$groups{$_}}),"\n" for sort keys %groups;
}
