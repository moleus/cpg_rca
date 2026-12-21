use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(min);
my $wave=shift // 'seventeenth';
die 'wave' unless $wave =~ /^(?:ninth|tenth|eleventh|twelfth|thirteenth|fourteenth|fifteenth|sixteenth|seventeenth)$/;
my $root="whole/results/$wave";
my $audit=index_by("$root/all-audit.csv",'issue');
my (%wanted,%keys,%ranks,%seen);
for my $t (rows("$root/targets.tsv.gz")) {
    my ($q,$m)=@$t{qw(issue method)};
    next unless $audit->{$q}{primary};
    ++$wanted{$q}{$m};
}
my @variants=qw(prior line_two line_only);
print join(',',qw(wave issue pool id method raw_exact raw_methods deep_receiver promoted_two promoted_only),@variants),"\n";
sub evaluate {
    my ($q,$candidates)=@_;
    my $c=$audit->{$q};
    die "$q pool" if $seen{$q}++ || @$candidates!=$c->{pool};
    my @edits=grep {$_->[2] && $keys{$_->[2]}==1} @$candidates;
    die "$q mapping" unless @edits==$c->{mapped};
    my $two=grep {$_->[3]} @$candidates;
    my $only=grep {$_->[4]} @$candidates;
    for my $e (@edits) {
        my @r;
        for my $col (0,3,4) {
            my $n=grep {
                my $ahead=$_->[0]>=$e->[0];
                !$col ? $ahead : $_->[$col]>$e->[$col] || ($_->[$col]==$e->[$col] && $ahead)
            } @$candidates;
            push @r,$n;
        }
        $ranks{$q}{$e->[1]}=$r[0];
        print join(',',$wave,$q,scalar(@$candidates),@$e[1,2,5,6,7],$two,$only,@r),"\n";
    }
    die "$q baseline" unless (min(values %{$ranks{$q}})//0)==$c->{initialized};
    %keys=();
}

open my $h,'-|','xz','-T1','-dc',"$root/methods.tsv.xz" or die $!;
chomp(my $head=<$h>);
my %i;
my @names=split /\t/,$head;
@i{@names}=0..$#names;
my @cols=@i{qw(issue id method production prior_score all_raw_exact all_raw_methods all_deep_receiver)};
die $head if grep {!defined} @cols;
my ($current,@pending);
while (<$h>) {
    my ($q)=split /\t/,$_,2;
    next unless $wanted{$q};
    if (defined $current && $current ne $q) {
        evaluate($current,\@pending);
        @pending=();
    }
    $current=$q;
    chomp;
    my ($id,$m,$prod,$v,$exact,$methods,$deep)=(split /\t/,$_,-1)[@cols[1..7]];
    my $two=0+!!($prod && $exact==2);
    my $only=0+!!($two && $methods<0 && $deep<0);
    my $label=$wanted{$q}{$m} ? $m : '';
    ++$keys{$m} if $label;
    push @pending,[$v||0,$id,$label,$two,$only,$exact,$methods,$deep];
}
close $h or die $?;
evaluate($current,\@pending) if defined $current;
die 'coverage' unless keys(%seen)==grep {$_->{primary}} values %$audit;
