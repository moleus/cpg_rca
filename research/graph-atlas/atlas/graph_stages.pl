use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(sum0);

my $wave=shift//'twentieth';
die 'wave' unless $wave eq 'twentieth' || $wave eq 'nineteenth';
my $root="whole/results/$wave";
my $content=index_by("$root/source-content.csv",'issue');
my $graphs=index_by("$root/graphs.csv",qw(issue view));
my $count=$wave eq 'twentieth'?39:70;
die 'inventory' unless keys(%$content)==$count && keys(%$graphs)==2*$count;
my @kinds=qw(local parameter instance static);
my @scopes=qw(local parameter field);
my @counts=qw(parsed methods boundMethods nodes edges syntax diagnostics sourceInvocations siteSource siteOther siteUncertain unvisitedSites boundAccess unboundAccess varSyntax);
push @counts,(map {"decl_$_"} @kinds);
push @counts,(map {("varAccess_".$_."_read","varAccess_".$_."_write")} @kinds);
push @counts,qw(varUnbound_read varUnbound_write);
push @counts,(map {("var_".$_."_mapped","var_".$_."_unbound","var_".$_."_ambiguous","var_".$_."_missing")} @scopes);
push @counts,qw(edge_assign edge_argument edge_load edge_store edge_receiver edge_return);
push @counts,qw(unattributedVariable unattributedInitializer);
my @obs=qw(anchors logMethods logs stack frameMethods frameCalls exactFrameNodes);
my @columns=(@counts,@obs);
print join(',',qw(issue repo view),@columns),"\n";

sub check {
    my ($k,$r)=@_;
    die "$k calls" unless sum0(@$r{qw(siteSource siteOther siteUncertain unvisitedSites)})==$r->{sourceInvocations};
    die "$k methods" unless $r->{boundMethods}<=$r->{methods} && $r->{logMethods}<=$r->{anchors}
        && $r->{frameMethods}<=$r->{stack};
    for my $scope (@scopes) {
        die "$k $scope syntax" unless $r->{"var_".$scope."_syntax"}==
            sum0(map {$r->{"var_".$scope."_".$_}} qw(mapped unbound ambiguous missing));
    }
    die "$k declarations" unless $r->{varSyntax}==sum0(map {$r->{"var_".$_."_syntax"}} @scopes);
    die "$k mapped" unless !$r->{varRepeatedSyntax} && sum0(map {$r->{"var_".$_."_mapped"}} @scopes)
        ==sum0(map {$r->{"varMapped_$_"}//0} (@kinds,'other'));
    for my $kind(@kinds) {
        die "$k $kind" unless $r->{"decl_$kind"}==($r->{"varMapped_$kind"}//0)+($r->{"varExtra_$kind"}//0);
    }
    die "$k initializers" unless $r->{unattributedInitializer}<=$r->{unattributedVariable}
        && $r->{unattributedInitializer}<=$r->{varUnbound_write};
    die "$k accesses" unless $r->{unboundAccess}==$r->{varUnbound_read}+$r->{varUnbound_write}
        && $r->{boundAccess}==sum0(map {$r->{$_}} grep {/^varAccess_/} keys %$r);
}
for my $k(sort keys %$content) {
    my $c=$content->{$k};
    my $prior=$graphs->{"$k/prior"} or die $k;
    for my $view (qw(prior all)) {
        my $g=$graphs->{"$k/$view"} or die $k;
        die "$k files" unless $g->{parsed}==$c->{paths} && $g->{manifest} eq $c->{manifest}
            && $g->{repo} eq $c->{repo} && $g->{parent} eq $c->{parent};
        for my $field(@columns) {
            $g->{$field}//=0 if $field=~/^var_\w+_(?:missing|ambiguous|unbound)$/;
            die "$k $field" unless defined($g->{$field}) && $g->{$field}=~/^\d+$/;
        }
        check($k,$g);
        for my $field(@counts,'digest') {
            die "$k drift $field" unless $g->{$field} eq $prior->{$field};
        }
        print join(',', $k,$g->{repo},$view,@$g{@columns}),"\n";
    }
}
